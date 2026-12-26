-- Optional local educational fixture, run after olist.sql in a single transaction.
SET LOCAL search_path TO logistics, pg_temp;
SET LOCAL TIME ZONE 'America/Sao_Paulo';

-- One row adds the attributes missing from dispatches. Origin, carrier, delivered
-- time and units stay in the existing ledger, dispatch and event tables.
CREATE TABLE demo_parcels (
 shipment_id bigint PRIMARY KEY REFERENCES shipment_dispatches,
 customer_id bigint NOT NULL REFERENCES core_bindings,
 shipper_id bigint NOT NULL REFERENCES core_bindings,
 destination text NOT NULL,
 dispatched_at timestamptz NOT NULL,
 promised_by timestamptz NOT NULL CHECK (promised_by > dispatched_at),
 grams integer NOT NULL CHECK (grams > 0),
 cm3 integer NOT NULL CHECK (cm3 > 0),
 freight_centavos integer NOT NULL CHECK (freight_centavos > 0)
);
CREATE TRIGGER immutable_rows BEFORE UPDATE OR DELETE ON demo_parcels
 FOR EACH ROW EXECUTE FUNCTION reject_mutation();
CREATE INDEX demo_movement_line ON stock_movements(shipment_line_id);
CREATE INDEX demo_plan_reservation ON shipment_lines(reservation_id);
CREATE INDEX demo_delivery_event ON shipment_events(shipment_id,event);

-- Map dates into the last 26 complete weeks of days ending yesterday.
CREATE TEMP TABLE parcels ON COMMIT DROP AS
WITH dates AS (
 SELECT *, row_number() OVER () AS seq,
  (current_date - 1 - (extract(isodow FROM current_date-1)::int-1-weekday+7)%7
    - week_back*7 + clock_seconds * interval '1 second')::timestamptz AS completion
 FROM parcel_source
), schedule AS (
 -- Continue the same weekly schedule past the right edge. Only materialize
 -- stock events that already happened, never a future delivery.
 SELECT *, 'BR-' || (seq + cycle * 10000) AS ref,
  completion + cycle * interval '182 days' AS delivered_at,
  completion + cycle * interval '182 days' - transit_seconds * interval '1 second' AS sent_at
 FROM dates CROSS JOIN (VALUES (0),(1)) AS cycles(cycle)
)
SELECT *, sent_at::date - stock_days AS received_on,
 'IN-' || origin || '-' || (sent_at::date-stock_days)::text AS receipt,
 (ARRAY['Sao Paulo','Rio de Janeiro','Belo Horizonte'])[city+1] AS destination,
 (ARRAY['Azul Market','Lima Home','Sol Stores','Coral House','Serra Goods','Verde Shop'])[buyer+1] AS customer,
 (ARRAY['Atlas Supply','Nova Trade','Cedar Textiles','Vale Goods'])[sender+1] AS shipper,
 (ARRAY['SP01','IB01'])[origin+1] AS warehouse,
 (ARRAY['Swift Parcel','Pico Express','Luna Freight'])[courier+1] AS carrier
FROM schedule WHERE sent_at::date-stock_days < current_date;

INSERT INTO core_bindings(kind,external_key,snapshot,valid_from)
SELECT kind, name, jsonb_build_object('name',name,'fixture',true), current_date-260
FROM (
 SELECT 'item' AS kind,'SKU-' || sku AS name FROM parcels
 UNION SELECT 'location',warehouse FROM parcels
 UNION SELECT 'carrier',carrier FROM parcels
 UNION SELECT 'customer',customer FROM parcels
 UNION SELECT 'supplier',shipper FROM parcels
) AS bindings;
ANALYZE core_bindings;
CREATE TEMP TABLE manifest ON COMMIT DROP AS
SELECT p.*, i.id AS item_id, w.id AS location_id, c.id AS customer_id, s.id AS shipper_id
FROM parcels p
JOIN core_bindings i ON i.kind='item' AND i.external_key='SKU-' || p.sku
JOIN core_bindings w ON w.kind='location' AND w.external_key=p.warehouse
JOIN core_bindings c ON c.kind='customer' AND c.external_key=p.customer
JOIN core_bindings s ON s.kind='supplier' AND s.external_key=p.shipper;
ANALYZE manifest;

-- Consolidate inbound units into a daily receipt at each warehouse.
INSERT INTO receipts(delivery_ref,request_key,received_on,created_at)
SELECT DISTINCT receipt,'parcel-demo-v1',received_on,received_on + time '08:00' FROM manifest;
INSERT INTO receipt_lines(receipt_id,line_number,item_id,location_id,quantity,source_ref)
SELECT r.id,row_number() OVER (PARTITION BY r.id ORDER BY m.ref),item_id,location_id,1,m.ref
FROM manifest m JOIN receipts r ON r.delivery_ref=m.receipt;
INSERT INTO stock_movements(item_id,location_id,quantity,movement_type,as_of,receipt_line_id,source_ref,request_key,created_at)
SELECT l.item_id,l.location_id,l.quantity,'receipt',r.received_on,l.id,l.source_ref,r.request_key,r.created_at
FROM receipt_lines l JOIN receipts r ON r.id=l.receipt_id WHERE r.request_key='parcel-demo-v1';
ANALYZE stock_movements;

INSERT INTO stock_reservations(item_id,location_id,order_ref,quantity,request_key,created_at)
SELECT item_id,location_id,ref,1,'parcel-demo-v1',sent_at-interval '1 hour' FROM manifest WHERE sent_at < current_date;
INSERT INTO shipments(shipment_number,order_ref,request_key,created_at)
SELECT ref,ref,'parcel-demo-v1',sent_at-interval '30 minutes' FROM manifest WHERE sent_at < current_date ORDER BY substring(ref FROM 4)::int;
INSERT INTO shipment_lines(shipment_id,reservation_id,quantity)
SELECT s.id,r.id,1 FROM shipments s JOIN stock_reservations r USING(order_ref)
WHERE s.request_key='parcel-demo-v1';
ANALYZE shipment_lines;
INSERT INTO stock_movements(item_id,location_id,quantity,movement_type,as_of,reservation_id,
 shipment_id,shipment_line_id,source_ref,request_key,created_at)
SELECT m.item_id,m.location_id,-l.quantity,'shipment',m.sent_at::date,l.reservation_id,
 s.id,l.id,m.ref,s.request_key,m.sent_at FROM manifest m
 JOIN shipments s ON s.shipment_number=m.ref JOIN shipment_lines l ON l.shipment_id=s.id;
INSERT INTO shipment_dispatches(shipment_id,carrier,tracking_ref,as_of,request_key)
SELECT s.id,m.carrier,m.ref,m.sent_at::date,s.request_key
FROM manifest m JOIN shipments s ON s.shipment_number=m.ref;
INSERT INTO shipment_events(shipment_id,event,occurred_at,request_key,created_at)
SELECT s.id,CASE WHEN cycle=0 THEN 'delivered' ELSE 'in_transit' END,
 CASE WHEN cycle=0 THEN m.delivered_at ELSE m.sent_at END,s.request_key,
 CASE WHEN cycle=0 THEN m.delivered_at ELSE m.sent_at END
FROM manifest m JOIN shipments s ON s.shipment_number=m.ref;
INSERT INTO demo_parcels
SELECT s.id,customer_id,shipper_id,destination,sent_at,
 sent_at+promised_seconds*interval '1 second',grams,cm3,freight_centavos
FROM manifest m JOIN shipments s ON s.shipment_number=m.ref;

CREATE VIEW demo_deliveries AS
SELECT p.*, c.external_key AS customer, b.external_key AS shipper, w.external_key AS warehouse,
 d.carrier,e.occurred_at AS delivered_at,
 extract(epoch FROM e.occurred_at-p.dispatched_at) AS transit_seconds,
 greatest(0,extract(epoch FROM e.occurred_at-p.promised_by)) AS late_seconds
FROM demo_parcels p
JOIN core_bindings c ON c.id=p.customer_id AND c.kind='customer'
JOIN core_bindings b ON b.id=p.shipper_id AND b.kind='supplier'
JOIN shipment_dispatches d USING(shipment_id)
JOIN shipment_events e USING(shipment_id)
JOIN stock_movements m USING(shipment_id)
JOIN core_bindings w ON w.id=m.location_id AND w.kind='location'
WHERE e.event='delivered' AND m.movement_type='shipment';

-- Abort the entire import on join loss, temporal drift, duplicate counting,
-- missing stock, sparse groups or changed public-source distributions.
DO $$
BEGIN
 IF (SELECT count(*) FROM demo_deliveries)<>6718 OR
    (SELECT count(DISTINCT shipment_id) FROM demo_deliveries)<>6718 OR
    (SELECT count(*) FROM demo_deliveries WHERE late_seconds>0)<>423 OR
    EXISTS (SELECT FROM demo_deliveries WHERE delivered_at>=current_date OR transit_seconds<=0
              OR promised_by::time<>time '00:00') OR
    EXISTS (SELECT FROM stock_levels WHERE on_hand<0 OR reserved<>0) OR
    (SELECT sum(on_hand) FROM stock_levels)<>(SELECT count(*) FROM manifest WHERE sent_at>=current_date) OR
    EXISTS (SELECT FROM stock_movements WHERE as_of>=current_date) OR
    EXISTS (SELECT FROM shipment_events WHERE occurred_at>=current_date) OR
    (SELECT count(*) FROM stock_movements WHERE as_of>=current_date-182 AND movement_type='shipment')<>6718 OR
    (SELECT count(*) FROM stock_movements WHERE as_of>=current_date-182 AND movement_type='receipt')<>6718 OR
    (SELECT count(*) FROM stock_movements a JOIN stock_movements b USING(source_ref,item_id,location_id)
     WHERE a.movement_type='receipt' AND b.movement_type='shipment' AND a.as_of<b.as_of
     AND a.quantity=1 AND b.quantity=-1)<>(SELECT count(*) FROM shipments) OR
    (SELECT count(DISTINCT customer) FROM demo_deliveries WHERE delivered_at::date>=current_date-30)<>6 OR
    (SELECT count(DISTINCT shipper) FROM demo_deliveries WHERE delivered_at::date>=current_date-30)<>4 OR
    (SELECT count(*) FROM (SELECT warehouse,destination,carrier FROM demo_deliveries
     GROUP BY 1,2,3 HAVING count(*)>=30) groups)<>18 OR
    EXISTS (SELECT warehouse,destination,grams,cm3,freight_centavos,transit_seconds,
                   greatest(0,transit_seconds-promised_seconds) FROM manifest WHERE cycle=0
            EXCEPT ALL
            SELECT warehouse,destination,grams,cm3,freight_centavos,transit_seconds,late_seconds
            FROM demo_deliveries)
 THEN RAISE EXCEPTION 'Parcel fixture failed integrity checks';
 END IF;
END $$;
