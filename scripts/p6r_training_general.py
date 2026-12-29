"""Authored one-turn preferences for counting, money and time. See p6r_data.parse."""
DATA = """
train CF customer-billing-frequency
When Azul Market gets billed for freight, how many delivered parcels is that this month?
For the shipping invoice review, just tally the deliveries into Lima Home.
Doing billing for Verde Shop. Need a delivery count for the previous month.
Leave the reais off the ledger this time. Number of parcels delivered to Sol Stores?
I know what we charged Coral House. What's the number of deliveries behind it for last week?

train CF carriers-used-per-origin
Checking courier fees by depot. How many different carriers did each warehouse use?
Before I price out contracts, give me the number of unique delivery companies per origin.
For the budget, tally distinct couriers at each shipping site in the last 39 days.
Not how much each carrier charged. Count the different carriers serving SP01.
Our invoice lists lots of line items. How many separate carriers delivered out of IB01?

train CR trip-incidence
Forget the route score, I just need each courier's number of trips in September.
Can we see the count of completed runs on SP01 to São Paulo per company rather than percentages?
For the carrier review I need a tally of deliveries from IB01 to Rio per transport company.
Swift Parcel, how many consignments did they actually deliver yesterday?
Put the delivery companies side by side with the number of parcels each dropped off.

train CR carrier-network-breadth
Who served the greatest number of distinct destination cities among the couriers?
Looking at coverage by transport provider, count different cities reached by each.
For Luna Freight, how many towns did that courier deliver into over the last 16 days?
For each of our delivery companies I'd like a tally of unique destinations at city level from IB01.
Compare delivery networks by counting cities per courier. No timeliness test.

train CD shipper-late-piece-tally
For Cedar Textiles, what's the number of packages that came in behind schedule?
Don't total the hours. How many Vale Goods deliveries missed the promise?
Last month, give me the late parcel tally per sender for the delay review.
Counting missed promises on outbound orders from Nova Trade. Number delivered late?
Which shipper accounts for the fewest late deliveries, counting pieces?

train CD punctual-customers
In the delay report, how many different customers got anything on time?
Tally distinct buyers whose deliveries made the promise last week.
Prompt arrivals only. How many unique recipients does Swift Parcel have on those?
For the last 22 days, give me a count of customers with punctual deliveries.
Instead of measuring lateness, count distinct buyers receiving parcels by the due date.

train CT short-journey-census
How many deliveries spent less than 57 hours travelling?
Do a tally by destination of parcels with a journey lasting at least 13 days.
Count the packages on the road for exactly 100 hours. Does that happen?
I'd like a breakdown by warehouse of how many trips were over 11 days long.
Need a piece count on the speedy runs, transit at or below 29 hours.

train CM heavyweight-by-buyer
Customers with large boxes, how many deliveries per customer weighed over 8 kg?
A piece is heavy here if it's 4700 g or more. Who received the most such pieces?
How many items did Verde Shop get above 5.25 kilograms in weight?
I need the number in each buyer's heavy freight column. Include parcels above 850 g.
Count by recipient for packages under 0.9 kg. No combined weight needed.

train CV cube-oversize-units
One figure for each city showing how many boxes filled more than 42 litres.
Tiny parcel study. Number of deliveries below 3100 cm3, please?
For this month's cartons up to 8 L, give me the parcel total in units.
Looking for a tally of packages larger than 0.052 m³ on the Rio deliveries.
Which destination had the most boxes occupying 18 litres or more?

train CG hands-on-intake
I know how receiving works now. Give me what SP01 took in yesterday in units.
Can you run the incoming goods count for the last 19 days here?
On my first shift I want the actual quantity received at IB01 in the previous week.
Show me a real result for units booked in over 6 weeks rather than the instructions.
I've found the receiving page. Need yesterday's inbound parcel tally by site.

train CU dispatch-records
Warehouse dispatch record total in pieces for a 12 day window, please.
Loading bay numbers. How many units did the warehouses ship out this month?
Just tell me what left our sites in parcel counts during the last fortnight.
I need the tally of outbound shipments at SP01 for the warehouse log.
Record check for yesterday, quantity sent out from IB01?

train CU distinct-sender-footprint
How many different sellers do we have in the parcel data over the last 2 months?
Ignore the order count. I want unique senders on completed runs this week so far.
Check the register for me, number of shippers whose goods were delivered yesterday?
Can we measure supplier participation as a count of distinct sending businesses?
Count the parties we ship for, once per sender in the past 34 days.

dev CU courier-buyer-intersections
Tally unique accounts served by each courier, buyer side only.
Who has the fewest different clients receiving packages among the carriers?
Count distinct customer names for deliveries handled by Luna Freight this month.
If we collapse repeated buyers to one per carrier, how many buyers remain per carrier?
Can you give vendor management the count of delivery recipients by transport partner?

dev CD late-city-comparison
By destination city, how many consignments missed the promised day last month?
We're reviewing delays geographically. City with the lowest number of late packages?
Separate out the overdue arrivals by town and give a piece total for each.
Missed delivery dates into Belo Horizonte yesterday, how many parcels did that affect?
For the delay meeting I need the highest city tally of parcels that came in late.

dev CM exact-mass-channel
How many deliveries have a recorded mass of exactly 500 g from each sender?
Equal to a kilo, no allowance either side. Count those for me by shipper.
Number of 2.5 kg shipments by sending account, using exact parcel weight?
For Atlas Supply, did we deliver any parcels weighing 740 grams exactly? Give the count.
I'd like the exact 1200 g category in delivered units per supplier.

train FC courier-mean-price
What do the couriers cost on average per completed delivery?
Per delivery company, show the mean amount billed for transport last month.
I have the trip counts. Now I'd like mean freight paid per carrier.
How many reais did a shipment with Luna Freight cost on average this week?
Average transport charge by logistics provider, using deliveries over the last 38 days.

train FC buyer-middle-bill
What's the typical parcel charge for each buyer? Use the median.
Give me the middle shipping price for purchases delivered to Sol Stores.
For Lima Home deliveries in the prior month, find the median freight cost.
By customer show the median delivery charge rather than the number of orders.
Who paid the smallest median freight charge among our receiving accounts?

train FR route-cheapest-operator
Compare couriers from IB01 to Rio de Janeiro by the lowest mean freight cost.
On the SP01 run into São Paulo, which carrier has the best average shipping price in BRL?
To Belo Horizonte from SP01, name the carrier with the cheapest median transport fee.
Don't score speed on the IB01 to São Paulo lane. Rank couriers by smallest average cost.
For SP01 to Rio shipments, which delivery company charged the least on average?

train FD miss-expense
Total transport fees on consignments that missed their promise, by customer please.
What have we spent shipping late-arriving parcels into São Paulo over 7 weeks?
For Azul Market only, sum the charges for deliveries after the deadline.
We're costing missed promises. How much in total shipping charges on those deliveries last month?
Add the freight amounts on overdue deliveries shipped by Cedar Textiles.

train FD price-of-punctuality
What was our average delivery charge on boxes that arrived on time for Serra Goods?
Give me the median shipping amount on Vale Goods parcels that met the promise.
For early or punctual arrivals, compare average freight charges per destination.
Can I see the biggest transport fee among shipments delivered by their due date?
For this month's on-time drops only, what's the lowest freight cost we recorded?

train FM heavy-freight-pricing
Show me the average fee for getting boxes above 4800 g to the customer.
For deliveries weighing at least 7 kg, was the median freight high? Give the BRL amount.
Where's the highest mean shipping cost by city on parcels heavier than 1350 grams?
Give me the median freight charged on items exceeding 0.75 kg from warehouse IB01.
Sort out the bulky weights above 11 kg and tell me the total cost to ship them.

train FM partial-rate-mass
I have a parcel weighing 2.35 kg. What's my estimated delivery charge to Belo Horizonte?
Can we price a 620 g package into Rio if I haven't measured the carton yet?
Need a freight quote. All I have so far is the 9 kg weight.
How much to get a 1400 gram box to Sao Paulo? I'll get the volume shortly.
Planning to ship to Rio de Janeiro, parcel comes in at 3200 g. Estimate the fee?

train FV tiny-box-rates
I want the delivery cost per parcel on average for boxes under 3400 cm³.
Find the median freight amount for completed deliveries no larger than 6.7 litres.
For SP01 deliveries below 0.003 m3, how much did freight come to altogether?
Can you give freight in reais on average by sender for cartons up to 9 L?
Of deliveries taking less than 14000 cm3, which one had the largest charge? Just the amount.

train FV partial-rate-cube
Quote needed into Sao Paulo for a 31 litre carton. Weight is still to come.
Can you price a consignment with 0.046 m³ of space going to Belo Horizonte?
Estimate freight on my shipment to Rio de Janeiro, volume 5600 cm3.
I've got the capacity, 12 L. What's it likely to cost to send this box?
Could you estimate transport fees for a parcel occupying 8800 cm3 bound for São Paulo?

train FT short-transit-spend
For journeys under 45 hours, show mean shipping charges for each city.
Past deliveries with transit no longer than 9 days. What was the highest shipping cost?
How much did we spend in total sending parcels that arrived within 61 hours of dispatch?
Lima Home, boxes on the road for fewer than 6 days, median freight please.
Add the freight for deliveries that got to their destination in under 77 hours.

train FG practical-price-check
I understand what a quote is, can I have an estimate for sending to Rio now?
Please run the shipping estimate for a parcel to Belo Horizonte. What's the charge?
Instead of a walkthrough give me the actual median cost of shipping to São Paulo.
I'm new to the quoting screen. Get me a freight estimate on this parcel please.
I can fill in missing details. Can you work out likely delivery charges for me?

train FU maximum-depot-outlay
Most expensive shipment by dispatch site, just show the maximum freight value per warehouse.
I need the single biggest carriage fee recorded at each shipping depot.
For completed deliveries from SP01 in the last 15 days, what's the highest freight amount?
Show the peak transport charge of packages shipped out of IB01 last week.
How expensive was the priciest delivery last month in freight terms?

dev FT drawn-out-transit-bills
What was the typical shipping cost for runs over 234 hours? Give the median.
Total delivery spend for trips longer than two weeks in transit, please.
Of parcels that took at least 17 days to get there, how much did the cheapest cost to ship?
For trips lasting over 137 hours, what's the average amount spent on transport per buyer?
I want freight cost for long hauls over 21 days, specifically the median BRL figure.

dev FM lightweight-cheapest
Look for the lowest delivery charge for packages under 450 grams.
How cheap was the cheapest delivery of a parcel weighing at most 1.4 kg?
Which sender had the smallest average freight on anything weighing less than 825 g?
Get me minimum shipping cost by destination on boxes under 3 kg.
Freight on the lighter orders, please. Minimum charge for weights below 6600 grams.

dev FR high-cost-lane
From SP01 into Rio, rank the carriers by highest average delivery fee.
Which courier has the priciest median charge on the IB01 run to São Paulo?
No timeliness comparison, I want the highest single freight amount per courier into Rio de Janeiro.
Show what the most expensive trip cost per provider on SP01 to Belo Horizonte.
For each transport company I need the top freight charge for deliveries on the IB01 to Rio lane.

train TC courier-duration-range
How many hours did each carrier's slowest trip take?
Longest haul for Swift Parcel. I want the elapsed journey time.
For each delivery company, show the most hours a parcel spent in transit in the last 42 days.
Need the maximum travel time we saw with Luna Freight over the past quarter.
Can I get the longest delivery duration by courier, expressed in days?

train TF freight-review-hours
I'm reviewing freight charges, but right now I need the mean journey time per shipper.
For the cost report, show how long parcels travelled on average from IB01.
For Cedar Textiles replace the money column with the median number of hours on the road.
Skip the delivery prices. What was the average time to get a box to Rio?
Inside the freight review we're comparing average travel durations by destination.

train TD late-travel-mean
For late parcels into São Paulo what was the average trip length in hours?
On the ones that missed the due date, tell me how long in transit on average for each courier.
From dispatch to arrival, mean elapsed time for Nova Trade's tardy deliveries.
Lateness is a filter. I want journey hours on average for those delayed arrivals.
Can you average the actual time spent travelling on shipments delivered behind schedule last month?

train TD punctual-journey-extreme
For punctual deliveries into Belo Horizonte from IB01, what was our fastest transit time?
On shipments that made the deadline, get the longest duration from warehouse to customer.
What's the minimum transit time on the punctual packages out of SP01?
For each destination find the longest trip in hours among those that met the delivery date.
Time taken by the fastest of Coral House's on-time orders?

train TD completed-hours
Add up all hours between shipping and delivery on Serra Goods orders, including early arrivals.
Show the total time parcels were travelling to the buyer under shipper Vale Goods.
For each account we deliver to, sum the complete trip durations across last month.
How much journey time did Atlas Supply boxes accumulate from dispatch to delivery?
Collect all hours spent en route for Azul Market, not just the hours after deadlines.

train TR median-by-provider
I need the middle travel time for each delivery company on SP01 departures.
Can we compare median hours in transit across couriers for the last 47 days?
Per carrier I want the median trip duration in hours.
Checking typical speed. Which company has the lowest median dispatch-to-delivery time?
For deliveries into Belo Horizonte show each transport firm's median time on the road.

train TR fastest-lane-time
How quickly did the fastest parcel get to Rio de Janeiro from SP01, measured in hours?
From IB01 to Belo Horizonte, what's the minimum elapsed shipment time?
I want the quickest transit recorded by each courier on the SP01 to São Paulo route.
For IB01 runs into Rio compare the carriers' shortest journey durations.
On our São Paulo lane out of IB01, show the fewest hours between dispatch and arrival.

train TR worst-average-trip
Which warehouse has the slowest average trip time into São Paulo?
Compare providers on average duration and tell me who took the longest.
From IB01 what was the highest mean delivery time by city?
Which of our carriers shows the worst average hours on the road for orders to Verde Shop?
Where are we seeing the longest journeys on average? Break the winner out by sender.

train TM heavyweight-speed
For shipments with mass above 9300 grams, how many hours did transit average?
Show the shortest travel time by warehouse on loads of at least 6 kg.
Which city had the biggest average journey time for parcels over 1325 g?
Median delivery duration on orders heavier than 13 kilograms out of SP01?
For large shipments over 2.75 kg, tell me how many hours the slowest took.

train TV small-carton-speed
How long was the average journey on parcels under 8.2 L?
I want elapsed time for boxes smaller than 10000 cm3. Median across finished trips, please.
For tiny consignments up to 5 litres, give maximum transit hours by customer.
Which provider has the lowest average trip duration on boxes below 0.017 m³?
Find the minimum dispatch-to-delivery hours for shipping volumes under 6900 cm³.

train TG shipment-clock-example
Can you calculate the actual mean time in transit for my deliveries this month?
Now that I understand the transit metric give me last week's median time in hours.
Show me a real number for average journey length in hours across the last 26 days.
I read the help on shipping times. What's the shortest time from dispatch to delivery in our data?
Get the actual transit report please. Highest travel time in hours for yesterday's arrivals.

train TU historic-transport-time
Dispatch-to-drop elapsed time for the fastest parcel on record to Lima Home?
I'm looking for historical trip time only. Give me the mean for IB01 last month.
On completed shipments in September, what's the longest time on the road?
For packages received by Sol Stores, what's the typical delivery time? Use the median duration.
How long was the shortest journey into Rio over the last 64 days?

dev TR total-carrier-hours
In our transport review, how many hours did all trips for each courier add up to?
Compare total time spent carrying parcels across providers for the past month.
On the IB01 to Rio run, add up trip hours for each carrier.
For Pico Express, combined journey duration of all deliveries for the last 36 days?
List courier names with accumulated dispatch-to-arrival time in hours.

dev TF invoice-window-volume
For last month's freight invoices I need time in transit by buyer, longest trip each.
I already know what we spent. What's the maximum time a package took getting to Lima Home?
For our accounts team, which recipient has the highest median time from shipping to delivery?
Take our delivery charge review and give each customer's peak hours travelling instead.
Forget billing. Show me the fastest recorded delivery duration per receiving account.

dev TD overrun-trip-minima
Of all deliveries after their due date, what's the least time a box spent travelling?
I want the shortest elapsed journey to each city where the promise was missed.
For Cedar Textiles only, minimum hours on the road among the deliveries that were late.
When the parcel came behind schedule, what's the fastest shipping-to-delivery time we still achieved?
Which courier had the quickest average transit time on late parcels?
"""
