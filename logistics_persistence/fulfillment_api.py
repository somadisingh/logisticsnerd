"""Owner-authenticated HTTP interface for existing stock shipping commands."""
from datetime import date
from typing import Annotated, Any, Callable, Literal

from fastapi import Depends, FastAPI, Query
from pydantic import AwareDatetime, Field, model_validator
from starlette.responses import JSONResponse

from .http_models import Command, PositiveInt, PositivePathInt

Text = Annotated[str, Field(min_length=1, max_length=200)]
Reference = Annotated[str, Field(min_length=1, max_length=500)]


class ShipmentInput(Command):
    shipment_number: Text
    order_ref: Text


class ShipmentLineInput(Command):
    reservation_id: PositiveInt
    quantity: PositiveInt


class ReserveInput(Command):
    demand_line_id: PositiveInt
    quantity: PositiveInt
    location_id: PositiveInt | None = None
    as_of: date | None = None


class DispatchInput(Command):
    carrier: Text
    as_of: date
    label_ref: Reference | None = None
    tracking_ref: Reference | None = None

    @model_validator(mode='after')
    def has_reference(self):
        if not (self.label_ref or self.tracking_ref):
            raise ValueError('A label or tracking reference is required to dispatch')
        return self


class TrackingInput(Command):
    event: Literal['in_transit', 'out_for_delivery', 'delivery_failed', 'delivered', 'exception']
    occurred_at: AwareDatetime
    detail: Annotated[str, Field(max_length=4000)] | None = None


def register_routes(app: FastAPI, connection: Callable, public_json: Callable, local_guidance_connection: Callable) -> None:
    from . import fulfillment, stock

    prefix = '/api/fulfillment'

    @app.get(prefix + '/workspace')
    def workspace(conn: Any = Depends(connection)) -> Any:
        return public_json(fulfillment.workspace(conn))

    @app.get('/internal/local-shipping-guidance')
    def guidance(order_ref: Annotated[str, Query(min_length=1, max_length=200)],
                 conn: Any = Depends(local_guidance_connection)) -> Any:
        return JSONResponse(public_json(fulfillment.guidance_snapshot(conn, order_ref)),
                            headers={'Cache-Control': 'no-store'})

    @app.get(prefix + '/alerts')
    def alerts(as_of: date | None = None,
               expiry_within_days: Annotated[int, Query(ge=0, le=365)] = 30,
               conn: Any = Depends(connection)) -> Any:
        return public_json(fulfillment.stock_alerts(
            conn, as_of=as_of, expiry_within_days=expiry_within_days))

    @app.get(prefix + '/shipments')
    def shipments(conn: Any = Depends(connection)) -> Any:
        return public_json(fulfillment.list_shipments(conn))

    @app.get(prefix + '/shipments/{shipment_id}')
    def shipment(shipment_id: PositivePathInt, conn: Any = Depends(connection)) -> Any:
        return public_json(fulfillment.shipment(conn, shipment_id))

    @app.post(prefix + '/shipments', status_code=201)
    def create_shipment(body: ShipmentInput, conn: Any = Depends(connection)) -> Any:
        return public_json(fulfillment.create_shipment(conn, **body.model_dump()))

    @app.post(prefix + '/shipments/{shipment_id}/lines', status_code=201)
    def add_line(shipment_id: PositivePathInt, body: ShipmentLineInput, conn: Any = Depends(connection)) -> Any:
        return public_json(fulfillment.add_shipment_line(conn, shipment_id=shipment_id, **body.model_dump()))

    @app.post(prefix + '/shipments/{shipment_id}/dispatch')
    def dispatch(shipment_id: PositivePathInt, body: DispatchInput, conn: Any = Depends(connection)) -> Any:
        payload = body.model_dump()
        payload['as_of'] = body.as_of.isoformat()
        return public_json(fulfillment.dispatch(conn, shipment_id=shipment_id, **payload))

    @app.post(prefix + '/shipments/{shipment_id}/events', status_code=201)
    def record_event(shipment_id: PositivePathInt, body: TrackingInput, conn: Any = Depends(connection)) -> Any:
        payload = body.model_dump()
        payload['occurred_at'] = body.occurred_at.isoformat()
        return public_json(fulfillment.record_tracking_event(conn, shipment_id=shipment_id, **payload))

    @app.post(prefix + '/reservations', status_code=201)
    def reserve_stock(body: ReserveInput, conn: Any = Depends(connection)) -> Any:
        return public_json(fulfillment.reserve_stock(conn, **body.model_dump()))

    @app.post(prefix + '/reservations/{reservation_id}/release')
    def release_reservation(reservation_id: PositivePathInt, body: Command, conn: Any = Depends(connection)) -> Any:
        return public_json(stock.release(conn, reservation_id, body.idempotency_key))
