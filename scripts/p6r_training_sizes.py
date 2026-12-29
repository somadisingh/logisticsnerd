"""Offline Phase 6 material for mass, volume and unsupported quantities."""

DATA = """
train MC weigh-depot-output
We've counted the shipments, how heavy were they altogether from IB01?
Give me total kilos delivered from SP01 over the last month.
Our parcel tally needs a companion number. Sum of weight sent from each warehouse please.
What was the combined mass of all the parcels shipped out yesterday?
For deliveries from each depot last week, report kilograms in total rather than units.

train MF sender-scale-peak
I've got freight charges by sender. What was the heaviest parcel from each?
For a quote audit I need to see the maximum weight handled by each shipper.
What did the heaviest consignment out of Cedar Textiles weigh?
Charge band review. Show the largest mass in grams per sender in November.
Just how heavy did boxes shipped by Nova Trade get over the last 40 days?

train MF pricing-reference
We're redoing rate sheets for Rio. What's our average shipment weight to that city?
Use actual deliveries to get a typical weight in kg for the São Paulo tariff. Take the median.
My quote form needs a sample parcel mass. Use the average from completed SP01 deliveries.
What is the mean scale reading of boxes sent to Belo Horizonte? I'll price them elsewhere.
Could you find the median parcel weight for the lane from IB01 to Rio before we request a rate?

train MT weight-fast-deliveries
On trips shorter than 95 hours which package was the heaviest in grams?
Deliveries in under 3 days, how much did they weigh in all?
For packages on the road less than 80 hours find median weight.
Quick trips only. What did our average parcel weigh if we got it there within 5 days?
List combined kilos by destination for shipments whose transit time was below 7 days.

train MV dense-candidates
For cartons no bigger than 8 L, give me the highest recorded weight.
How heavy was the heaviest of the tiny parcels below 850 cm3?
Within our small box group under 0.01 m³, show peak mass by customer.
Sort shippers by maximum parcel weight on anything taking under 2400 cm3.
The capacity cut is 14 litres or less. Tell me the top weight in that batch.

train MV reverse-cube
Our storage spreadsheet has volume already. What's the greatest weight shipped from SP01?
Can we leave out cubic metres and get the median kilograms per box?
For the scale team I need mean parcel mass to Azul Market regardless of size.
Litres are irrelevant to me. I need a total in kg for deliveries to Rio.
Physical weight is what matters here. Besides the cube figures on file I need average weight per customer.

train MV roomy-average
If we only look at parcels over 23000 cm3, what do they weigh on average?
Large cartons, at least 19 L each. Give me a median weight for those deliveries.
For boxes bigger than 0.035 m3 can I see typical mass by warehouse, using the mean?
Average kilos per package when shipping volume exceeds 16 litres?
I want a median scale weight on items with more than 11000 cm3 of volume.

train MV lift-threshold
We know the load occupies a lot of space. How many kilos went out of SP01 in October overall?
Leave floor space aside and add up the physical weight shipped to Verde Shop.
The van has room. What does the full load from Atlas Supply last week weigh?
For lifting equipment selection I need the highest parcel weight that went by Swift Parcel.
Checking if we need a bigger lift rather than more storage. Largest mass per delivery site?

train MG understood-weighing
I get what the weight field means now. Calculate mean package weight to Serra Goods.
No need for the manual, just give me our median parcel mass.
I'd like real data this time. What was the heaviest delivery to Lima Home last month?
Yes I know it's reported in grams. What's the sum for Cedar Textiles?
Already familiar with the scale statistics. Run the minimum parcel weight report for October.

train MG courier-payload
Checking payloads by courier. Can I see a list of average parcel weights?
Show me how heavy a normal shipment with Luna Freight is, using median kg.
Tell me which carrier has the heaviest individual delivery on file, with its weight.
Which courier moves the lightest parcels on average? Return grams.
How much did a Pico Express delivery weigh at maximum across the whole period?

train MU shipping-weight
Shipping scale check. Give the lowest recorded parcel mass for September.
Include the package as dispatched. What was our lightest delivery from IB01?
Use weights on file. How little did the lightest São Paulo box weigh?
What's the smallest measured shipment weight for Sol Stores? I'll worry about packaging later.
Carton and all, find the lowest weight parcel sent by Vale Goods.

train MU extremes-calendar
For the last 19 days I want our heaviest shipment by mass.
Check the parcels we delivered on Monday for the greatest recorded weight.
Was our biggest parcel heavy last November? Give me its actual weight, highest of the month.
Highest weight in grams on shipments last week, please.
How heavy is the heaviest package over the past 3 months?

dev MF low-rate-band
For freight planning, ignore prices and find the smallest weight for each destination city.
How light was the lightest parcel we paid to ship to Belo Horizonte?
I need the bottom end of our weight range to check the carrier tariff to Rio. Minimum grams please.
Rank each city by weight of its lightest delivery so I can fix the base rate.
Cheapest band check, what's the minimum parcel mass shipped into São Paulo?

dev MV who-orders-heavy
Never mind the box dimensions, which customer gets the most kilos overall?
Who's at the top by total delivery weight? I want buyer names, leave capacity out.
List customers from least to most mass received in November, using total weight.
Find the account that took the smallest combined number of kilograms, regardless of parcel size.
Buying team wants all recipients ranked by weight delivered to them, no cubic units.

dev MT month-window-weight
I have a transit report already. Median parcel weight over the past 16 days?
Use last quarter as the period and give me average kilos per shipment.
What was the mean weight sent out in September? No trip time breakdown.
For deliveries last month can I get median mass per parcel in grams?
I'm after weights averaged over all October shipments, regardless of days en route.

train VC space-per-box
We have counts of boxes delivered. Find the mean space each took up in litres.
Tell me the typical volume of one shipment, using median cubic centimetres.
What was the average carton volume for all those deliveries in October?
I've only got the number of parcels. Can you pull average cubic metres per delivery in the last month?
Space consumed by an average package over the past 12 days, please.

train VF estimate-reference-carton
I need a sample size to get a freight estimate. Give me the median volume of a delivery to Lima Home.
We're putting together quotes, can I get the average box capacity shipped by Nova Trade?
Filling in the price form for Rio. What's the average package volume to that city in cubic centimetres?
To model our shipping fees, find the most cubic metres in a single shipment to Serra Goods.
Help me choose a representative volume in litres for the tariff. Mean for orders to Sol Stores?

train VF package-billing-space
For billing, rank the customers by how much space their deliveries took altogether.
I already have freight amounts, need total volume per buying account in the last 45 days.
Which customer gets the most cubic metres overall? Our rates depend on that.
The bill is split by recipient. Give me the combined volume for each of them in November.
What's the smallest cumulative volume any of our customers got? Include their name for the invoice.

train VT recent-cube-peak
Look over the past 17 days. What was the biggest package by volume?
Ignore length of trip and show the largest shipment in litres over the last week.
What was the highest parcel volume during the past 8 weeks?
Find the largest cube for a single delivery in the previous month. All journey times.
For deliveries over the last 43 days, max carton capacity in cubic centimetres?

train VM light-parcels-cube
How much space do boxes under 900 grams occupy on average?
Only consider shipments lighter than 3.25 kg. Which had the greatest volume? Give litres.
For a shipment weighing no more than 230 g, what's the median volume in our past data?
Give me sum of cubic metres across deliveries below 4 kg each.
Among packages lighter than 1.1 kg, find the minimum recorded volume.

train VM heavy-cargo
I'm looking at deliveries weighing at least 12 kg. Add the parcel volumes for me.
How many litres in total were delivered in boxes weighing over 8500 g?
For loads over 6.3 kg apiece, average size in cubic metres please.
Does a parcel above 3700 grams typically take much space? Use median cubic centimetres.
Maximum volume for heavy boxes, that's anything over 10 kg.

train VM volumetric-winner
Compare shippers by average parcel volume regardless of mass. Who is first?
Whose shipments need the most room per box on average? List sender and litres.
Our weights chart already covers kilos, I'd like median cube per shipper.
Sort the senders by volume of their largest package from smallest to largest.
Who ships the least volume in total, even if the packages are heavy?

train VM mass-irrelevant
Don't need grams this time, just how many cubic metres went to São Paulo altogether?
Total litres of packages to Rio is what I'm after, any weights welcome.
Weight is sorted out. Can I get the sum of parcel volume shipped into Belo Horizonte?
What's the combined cubic capacity for parcels delivered to Rio? I'm ignoring the scale.
The truck can handle the weight. How much cargo space did last week's São Paulo deliveries fill in all?

train VG actual-cube-stat
Thanks for the volume explanation, now calculate the median for Swift Parcel.
I know what a litre is. Show the smallest package by volume sent via Pico Express.
Can you run a report for me showing total cubic centimetres delivered by Luna Freight?
Show me how much space the average box with Swift Parcel took this month.
I can read the guide later, tell me the maximum parcel volume for Luna Freight.

train VG minimum-carton
Show the lowest recorded volume per parcel last month.
I'm learning this tool. How small in litres was our smallest delivery?
What was the minimum size in cubic metres for a single delivery in October?
How little space could a box take? Use the smallest volume in the data.
Can you find me the lowest shipment volume in cubic centimetres for the preceding 60 days?

train VU parcel-footprint
I only care about parcel capacity, not dimensions. Give me average cubic centimetres for on-time deliveries.
Parcels that made the promised date. What was their combined volume?
For deliveries that didn't miss the promise show the median litres per box.
Find how many cubic metres the punctual deliveries occupied altogether over the past 3 months.
What's the largest parcel volume of anything we delivered on schedule?

train VU actual-size
All I need is the total volume of the boxes that came in late.
Overdue deliveries last month, find the median capacity in litres per package.
How big in cubic metres was the largest late shipment?
For parcels that missed their delivery date I'd like average shipping volume, no dimensions.
Total cubic centimetres we delivered after the promise date, please.

dev VM space-by-carrier
Which courier hauled the greatest combined volume, regardless of weight?
Provide the total space shipped in litres per carrier. I have the kilograms already.
Rank delivery providers by cubic metres carried overall in September.
List each carrier's median volume per delivery, no mass figures needed.
Can I see which courier's typical box is smallest by volume? Use the average.

dev VG destination-size-ranking
Which city gets the bulkiest parcel on average? Show volume.
I can use the size report now, pull the smallest box volume by destination.
Rank cities on how many litres a typical package holds, based on median size.
Find the destination with the lowest average cube per shipment last month.
Show all cities with the largest single parcel volume sent to each.

dev VC carton-band
Take packages larger than 6 litres and calculate their total volume, no counts.
How many cubic metres did we send in boxes below 1400 cm3?
For shipments at least 0.04 m3 in size, how large was the average in litres?
I'm counting the smalls separately. Add up cubic capacity of cartons under 7 L.
Within the group above 25000 cm3, give the median box volume.

train UC labour-forecast
Our dock moved 50 parcels yesterday. What staffing level in labour hours will it require tomorrow?
How much paid time should IB01 schedule for unloading next week? I need a forecast.
Give me recommended weekly staffing in person-hours for SP01 during peak season.
I'm planning the dispatch shift. Estimate labour needs in hours for November.
Plan next month's staffing requirement from Lima Home parcel activity. How much labour time should we budget?

train UC throughput-rate
I have a parcel count. What's our processing speed in parcels per labour hour?
At IB01 how many shipments per minute of sorter time do we average?
How productive is my warehouse team measured in boxes per paid hour last month?
Calculate dispatches per picker shift for SP01.
Get the packing rate in cartons per staffed hour on October 12.

train UF product-margin
Freight is just an expense to me. What was the profit margin on orders to Verde Shop?
Average gross margin by shipper for the last 6 weeks please.
How profitable are the deliveries to São Paulo as a percentage of sales?
Show our net earnings per order after carriage and other costs.
We paid 24 reais for transport. How much profit did we make on the goods?

train UD penalty-formula
What contractual penalty do we owe Atlas Supply for missed dates this year?
Calculate late fees in reais due to Serra Goods for delays over 3 days.
I know the late hours. How much compensation have we agreed to pay buyers?
Send me the total service credits earned by Lima Home for late deliveries.
When Pico Express delivers past promise, what's our refund under the contract per day?

train UR reputation-index
Rank the carriers on the SP01 to Rio service by customer satisfaction stars.
What are the latest survey ratings for each delivery company?
Who's got the best net promoter score to Belo Horizonte?
For the last 35 days I'd like driver courtesy ratings for every courier on IB01 to São Paulo.
Pull the customer review score for Swift Parcel and Luna Freight.

train UT distance
From SP01 into Rio what's our usual driving distance in km?
I've got transit hours. Give me the longest route length in miles instead.
Total distance covered by the trucks over the past 14 days, please.
How far did last month's shipments travel on average? Report kilometres.
Compare delivery mileage across carriers serving São Paulo.

train UM packaging-share
What fraction of shipment weight went on packaging for Azul Market?
I need the average share of a parcel's mass due to filler and carton for the last 12 days.
Of that 4 kg parcel what percentage was product alone?
Calculate the ratio of packaging weight to contents weight for Cedar Textiles.
How much of the mass we ship is just wrapping in percentage terms?

train UM billable-weight
I need chargeable weight based on the dimensional factor in each courier's contract.
For cartons measuring 7 L, give the volumetric mass used on Luna Freight invoices.
What is the dimensional weight in kg on this package after the carrier divisor?
Show the greater of real and volumetric weight for my quote to Rio.
What billable kg would Swift Parcel assign a box with 8500 cm3 of volume?

train UV edge-length
For SP01 deliveries, how tall was the tallest box in centimetres?
How long is a typical package sent to Sol Stores? Give me the longest side in inches.
Median parcel width over the last 7 days please, already have volume.
We ship 22 L boxes. What's their mean height in mm?
What are the outside dimensions, length by width by height, of the largest carton?

train UV spare-capacity
What percentage of each van is filled on the run to São Paulo?
Calculate the percentage of empty space in our trailers on October dispatches.
What's the average truck fill factor for loads handled by Pico Express?
I need the share of space wasted across the fleet after loading these 500 boxes.
Our delivery volumes look small. What percentage of vehicle capacity did we actually use?

train UG customs-duty
How much import duty will I owe on the order for Coral House?
I need a number for my customs form. What is the duty on this shipment in reais?
Please calculate import tax on the 5 kg parcel coming my way.
I know how duties work. Tell me the tariff amount customs will assess.
Get me total duties paid for Nova Trade over the past month.

train UG live-weather
Give me a weather forecast for the next 3 delivery days at SP01.
How hot will it be at the Rio receiving site tomorrow afternoon?
What is today's risk of flooding on the route to São Paulo?
I need the predicted rainfall during next Monday's shift at IB01.
For the drivers, pull current wind speed at Belo Horizonte.

dev UG current-location
Where is my Azul Market shipment right now? I already tried the tracking guide.
Please show live coordinates of our next inbound parcel at IB01.
Give the latest known GPS position of the van carrying my 11 kg shipment.
Display all driver locations on a map as of this morning.
I want to locate the order on its way to Rio in real time.

dev UC market-growth
What's next month's projected growth rate for the number of orders from Vale Goods?
Forecast demand growth for both warehouses over the next 5 weeks in percentage terms.
I counted November's deliveries already. How fast will sales volume grow next year?
Expected growth in shipment demand for Rio over the coming quarter?
Predict the percentage increase in parcels we'll have to handle at SP01 in December.

dev UV packing-density
What was the average shipment density in kilograms per cubic metre for October?
Using both mass and volume can I get grams per litre for parcels to Verde Shop?
Box size isn't enough. I'd like the densest shipment on file, in g/cm3.
Compute average weight per unit of volume for deliveries in the last 18 days.
Which warehouse sends the lowest-density parcels on average? Show the ratio in kg per m3.
"""
