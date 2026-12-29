"""Offline Phase 6 material for delay reports, carrier reliability and help."""

DATA = """
train DC recipient-impact
I've counted the misses. How many hours late in all were we for Lima Home?
For Coral House skip the parcel tally and total the hours beyond promise.
How much late time went to Azul Market in the past 11 days? I already have the delivery count.
I need the size of the delay in hours across shipments to Serra Goods, whatever the number of boxes.
Count up the hours we ran behind on Sol Stores deliveries last month.

train DC dispatch-impact
We have order totals from Nova Trade. What fraction of the time in transit was delay?
Show how many late hours accumulated on Cedar Textiles shipments this month.
For goods from Vale Goods give me the share of journey hours beyond commitment, no shipment counts.
Instead of quantity shipped, total up sender Atlas Supply's delays in hours.
The number of late parcels isn't enough. Give me the hours overdue for Nova Trade over the last 20 days.

train DF buyer-claims
Setting up a refund for a customer. How many hours past promise did deliveries run altogether?
I'll price this out myself. Find total late hours for Sol Stores.
The claim from Azul Market needs documented delay in hours, not a money figure.
To work out a credit for Lima Home I need the cumulative time overdue last week.
No shipping fee figures please. Calculate the total hours we kept our buyer waiting beyond the agreed date.

train DF vendor-charges
Our carrier bills mention penalties. How late were deliveries from Atlas Supply over the past 8 weeks?
For a transport invoice dispute, give me one sender's share of trip time lost to lateness.
Nova Trade billing check. Get their late travel time in hours in September.
I've got the freight spend from Cedar Textiles but need the delivery delay summary for that shipper.
Calculating rebates for one shipper. How many hours behind schedule were their deliveries overall last week?

train DR customer-city-late
Take deliveries to Lima Home in Rio. How far behind promise were they altogether?
All carriers into São Paulo for Sol Stores, give cumulative delay in hours.
Need the hours overdue for Coral House in Belo Horizonte, include every courier.
For Serra Goods orders bound for Rio de Janeiro, show time lost after the promised day.
Summarize lateness for Azul Market on São Paulo deliveries over the last 18 days.

train DR warehouse-delay
Total hours after the promised day on SP01 deliveries to Verde Shop?
Focus on Sol Stores orders from IB01. Pull the delay summary across providers.
For SP01 how much time did we lose to late arrivals at Lima Home?
Show accumulated slippage in hours for IB01 shipments to Coral House last month.
I want a single delay figure regardless of courier for Azul Market deliveries out of SP01.

train DR vendor-city-late
For Cedar Textiles bound for Belo Horizonte can I see hours beyond the delivery date?
Get me the share of transit spent overdue across all Nova Trade shipments to Rio.
Atlas Supply, São Paulo destination. Combined delivery delays in hours please.
Look at the whole courier network into Rio de Janeiro for Vale Goods. What's the total time late?
Show delay as a percentage of time on the road for Cedar Textiles deliveries to São Paulo.

train DT buyer-ratio
What proportion of journey time was spent late on orders to Sol Stores in October?
How much of the time in transit for Serra Goods was beyond the promised day?
Give delay hours divided by all travel hours for Azul Market.
Over the last 23 days what percentage of transit time did Lima Home lose to late arrival?
For Coral House put the hours overdue in relation to total hours on the road.

train DT overdue-sum
For deliveries received by Verde Shop last week add only the time after the promise expired.
How many hours beyond schedule did Azul Market orders rack up during September?
Tell me the total time past the promised date for shipments to one customer this month.
Across all October orders for Serra Goods how long did we run late in hours?
I have total transit already. Show the combined hours over promise for Lima Home in November.

train DT sender-ratio
For Cedar Textiles what part of the whole transit duration is late time?
Show the ratio of overdue hours to total delivery hours for my shipper in the last 39 days.
Of all time travelling for Atlas Supply, how much was after the promised day as a percentage?
Vale Goods reports long journeys. What percentage of the travel time actually counted as late?
Turn hours late for Nova Trade deliveries into a fraction of all time between dispatch and receipt.

train DG actual-delay-account
I know the delay formula. Run the report for a customer over the last 4 weeks.
Show me how late we were for Vale Goods shipments. Use actual data.
I'm familiar with promise dates, calculate the hours overdue on Lima Home deliveries please.
Get the delay numbers for Atlas Supply. I don't need a tutorial.
I know the term now, give a delay summary for my buyer.

train DU parcel-mass-overrun
How late were shipments weighing more than 3 kg to Serra Goods?
For Nova Trade's parcels below 1300 g, calculate the proportion of transit time spent overdue.
Pull total delay hours for Lima Home deliveries of at least 7.2 kg.
Consider light boxes only, under 660 grams. How many hours late in all for Coral House?
What's the overall lateness for Vale Goods on packages heavier than 4 kg?

dev DC customer-no-name
I have order counts per account and need overdue hours for a particular buyer.
Can you tally the hours past promise for one of our customers?
One buyer delay summary please, I don't need a count.
I need time overdue for a customer over the past 14 days, add up the hours.
Ignore number of packages and tell me a buyer's share of transit spent waiting past due.

dev DR shipper-no-name
Across all couriers can I find a sender's accumulated delivery delay for last month? Please run it.
I'd like late hours for a specific shipper regardless of who carried the goods.
Please report a supplier's combined hours behind the promised delivery date.
What fraction of journey time for my shipper was late across the whole carrier network?
Give total hours late for one sender's deliveries to Rio in the last 34 days.

dev DG cube-delay
Find the actual delivery delay for Sol Stores on boxes under 5 L.
Calculate hours overdue for shipments to Azul Market over 11000 cm3 in size.
What was the share of journey time past promise for Atlas Supply on parcels bigger than 21 litres?
Need the delay report on Verde Shop deliveries no larger than 0.03 m3.
Can you show how late Nova Trade deliveries were when the items took more than 8700 cm3?

train RC success-rates
I have the parcel counts. What percent did each carrier get there on time from SP01 to Rio?
For the IB01 run to São Paulo, take deliveries on time over deliveries made by each courier.
Show success rates by provider for keeping promises from SP01 to Belo Horizonte. I know the totals.
What share of each carrier's shipments on the IB01 to Rio lane arrived when promised?
Compare the proportion that made the promised date by delivery company from SP01 to São Paulo.

train RC units-to-goal
Out of all parcels sent per carrier how many made the 8 day goal as a percentage, IB01 to Rio?
Get each courier's delivery rate within 110 hours on SP01 to Belo Horizonte. Skip simple counts.
Show shares of packages reaching São Paulo from SP01 in under 3 days per carrier.
What fraction of each provider's traffic into Belo Horizonte from IB01 took 12 days or less?
Calculate successes over total parcels by courier on the SP01 to Rio journey. Within 84 hours counts as success.

train RF contract-award
Bids are in for IB01 to São Paulo. Which carrier is best on delivery promises regardless of cost?
For a new contract between SP01 and Rio I need a provider comparison on punctuality, prices aside.
Compare carriers for meeting deadlines from IB01 to Belo Horizonte. We've already compared freight charges.
I know our shipping rate to Rio from IB01, which courier is most dependable for on-time delivery?
Cost is settled. Pick the best carrier by promised-date record on the São Paulo run from SP01.

train RD buyer-courier-score
For Lima Home orders from IB01 to Rio measure carrier performance on the promised day.
Show the percentage on time by provider for Sol Stores from SP01 into São Paulo.
On shipments to Verde Shop going SP01 to Belo Horizonte, who keeps delivery commitments most often?
Compare courier reliability for Coral House on the route from IB01 to São Paulo.
Measure each carrier's punctuality on SP01 deliveries to Azul Market in Rio.

train RD vendor-courier-score
Nova Trade wants on-time service rates by delivery company, SP01 to Rio.
Get a reliability comparison for the carriers taking Cedar Textiles orders out of IB01 to Belo Horizonte.
Atlas Supply shipments SP01 to São Paulo. Which provider is best at meeting promised dates?
Rank couriers by punctuality on Vale Goods packages between IB01 and Rio.
For Nova Trade which carriers keep promises most often on the SP01 run into Belo Horizonte?

train RD punctuality-review
How did each delivery service do on commitments last week between IB01 and Rio?
In the past 42 days which carriers hit promises most reliably from SP01 into São Paulo?
Give a carrier breakdown of on-time performance for November shipments from IB01 to Belo Horizonte.
We're reviewing delays. Compare carrier promise hit rates on SP01 to Rio over the past 4 weeks.
October courier scorecard for the IB01 to São Paulo run, by share delivered on time.

train RT elapsed-target-race
Who's best at getting packages to Rio from SP01 in less than 90 hours? Compare their hit rates.
From IB01 to Belo Horizonte which carrier meets the 10 day delivery goal most often?
Speed contest on the route out of SP01 into São Paulo. Highest success rate within 52 hours?
Which company has the strongest record of getting it there within 6 days from IB01 to Rio?
Rank providers from SP01 to Belo Horizonte by how often they beat 125 hours in transit.

train RT deadline-this-period
Past month, show courier performance within 9 days from IB01 to São Paulo.
In September how often did each company deliver under 54 hours on the SP01 to Rio run?
Over the last 40 days compare couriers on getting parcels to Belo Horizonte from SP01 within 7 days.
Provider track record from IB01 into Rio for this month. Use a goal of at most 144 hours.
Who achieved the best 5 day success rate over the last 12 weeks, IB01 out to Belo Horizonte?

train RT open-lane-time
I've got a 96 hour delivery deadline. What's the success percentage for each carrier?
Can you compare transport companies by how often shipments take less than 4 days?
Find me the carrier with the best record of meeting a target of 170 hours.
I need a courier comparison with a dispatch-to-drop limit of 6 days.
List the providers with their share delivered within 38 hours of shipping.

train RG open-lane-promise
I'm new here. Please run a general carrier performance report using promised dates.
Show me how well the carriers did with on-time delivery.
Please list delivery providers with their percentages of promises kept.
Give me an actual comparison of couriers for reliability.
Which carrier has the best track record for getting deliveries there by the agreed day?

train RG partial-lane-promise
I can read the percentages. Compare couriers on making commitments to São Paulo.
Get on-time performance for each provider serving Rio de Janeiro.
Who usually makes it by the promised date going to Belo Horizonte? Show rates by carrier.
Pull the actual courier comparison for punctuality into Rio.
Which delivery company has the best promise record to São Paulo in the last month?

train RU by-box-mass
For parcels over 5 kg find the most reliable company on IB01 to São Paulo using on-time rate.
Small shipments under 870 g from SP01 to Rio. Who delivers the most consistently by the promised day?
Compare carrier performance on boxes heavier than 2.4 kg from IB01 into Belo Horizonte.
From SP01 to São Paulo, see which couriers keep promises for anything below 400 grams.
Calculate on-time rates for every provider taking orders of at least 6 kg from SP01 to Belo Horizonte.

dev RD by-box-volume
Compare punctuality across carriers on boxes over 14 litres out of IB01 to Rio.
SP01 into São Paulo, what percentage of packages below 8200 cm3 arrived on time with each courier?
From IB01 to Belo Horizonte for parcels under 0.01 m3 show promise hit rates by provider.
Which carrier has the best on-time record for items bigger than 27 L on SP01 to Rio?
For boxes under 18000 cm3 to São Paulo from IB01 how did providers perform against promises?

dev RT missing-start-deadline
Rio shipments with a 5 day turnaround goal. How well did our transport providers fare against it?
Which courier has the highest share arriving in Belo Horizonte within 98 hours?
Compare the carriers reaching São Paulo in under 11 days as a percentage of their deliveries.
Pull the success rate by carrier for the 75 hour target going into Rio de Janeiro.
For Belo Horizonte arrivals in the last month find the provider most likely to meet a 9 day goal based on past results.

dev RU missing-end-promise
Which courier at SP01 is best on commitments? Use the share delivered on time.
How's the on-time record for each provider shipping from IB01?
Compare promise compliance by carrier out of SP01 over the last 16 days.
I need a timeliness comparison among delivery companies based on IB01 dispatches.
Find the share of promised dates kept by each courier handling SP01 shipments in October.

train GC inventory-meaning
If IB01 sends 6 units, does that count as a dispatch straight away or only after delivery?
Explain what the incoming and outgoing numbers on the warehouse screen represent.
What makes a receipt different from a completed delivery here?
Walk me through how to interpret a negative movement at SP01.
I see units received and units shipped. Can you explain why the two counts might differ?

train GF quote-inputs
For a shipping estimate to Rio, what information should I supply?
Explain how the freight estimator picks comparable parcels.
I'd like to learn about your pricing tool. Why does it need both weight and volume?
Does the quote use the mean or median of the historical charges?
Tell me what the range either side of an estimate represents, using a 20 L box as an example.

train GD late-formula
When you say delay fraction, which hours go in the denominator?
If an order arrives 2 days early, does that offset lateness on other parcels?
Explain what counts as late on the buyer report for Sol Stores.
Help me understand how promised dates become hours overdue.
What does a late time share of 4 percent mean for a shipper?

train GR interpreting-rates
Help me understand the percentages on the carrier comparison.
When a courier has only 6 recorded deliveries, why do they show up with a warning?
What would a 70 percent success rate for Swift Parcel tell me?
Can you explain how transport companies are sorted in the reliability report?
I'm confused about why an operator with a perfect on-time record might come last.

train GR performance-input
If I ask to compare carriers from IB01, do I have to name the destination too?
What's the difference between using promises and a 100 hour target in the courier report?
I want to understand what the carrier scorecard can do before I run it.
Please describe how the route comparison treats a delivery exactly at the time limit.
Is there a default performance target for the São Paulo lane if I leave it out?

train GT transit-meaning
Explain which events start and stop the transit clock.
Does a journey of 3 days include the time the parcel sat on the shelf before dispatch?
Help me understand what delivery duration means for a shipment from SP01.
What is the difference between time in transit and the reporting window?
When I read a trip time in hours, where do you measure from?

train GM scale-unit-rules
Can you explain which weight units the parcel search understands?
If I write 0.8 kg in a question do I need to convert that to grams myself?
Tell me how to express a lower weight limit in my search.
Do you accept decimals when I ask about boxes over 2.5 kilos?
I'd like a quick overview of filtering deliveries by mass.

train GM weigh-stat-meaning
Explain how to read median weight for shipments from Cedar Textiles.
Does average parcel mass of 900 g tell me most boxes are that heavy?
Help me choose between average and maximum weight for a lifting study.
What does a total weight per buyer mean on my report?
Can you give an example of how grouped parcel weights work?

train GV capacity-input
Talk me through filtering cartons by size in cubic metres.
What units are allowed for a package volume?
I use litres for box capacity. Explain how to ask for deliveries over 4 L.
If I enter 8000 cm3 as the size do I also need to tell you the dimensions?
Show me an example question using volume as a cutoff.

train GV cube-concepts
When I see volume on a parcel report, is it number of orders or physical space?
Explain the difference between a package's weight and its cubic capacity.
How should I interpret a volume reading of 15 litres for a parcel?
Help me understand what the volume column is telling me for Lima Home.
What does it mean to rank recipients by total volume sent to them?

train GU demo-orientation
Hi there, I'm in the parcel workspace for the first time.
I have 10 minutes before the shift. Can you introduce me to your main features?
Tell me a bit about yourself and what you do for warehouse teams.
What kinds of questions can I ask about deliveries to Rio?
Good morning from IB01. Could I get a quick tour of this assistant?

train GU scope-education
Describe the sort of shipment information you can access.
I want to learn about the limitations of this dataset before I start.
Do you use live orders or completed parcels for the reports?
Why might a query for a time window over 12 months come up short?
Can I see a list of the kinds of reports available for Atlas Supply?

dev GV demonstration-phrasing
Please write an example request I could use later to compare carton sizes across couriers.
I'd like help wording a question about total cubic metres going to Rio. No need to run it.
Give me a sample message for asking for the bulkiest box last month.
How would I phrase a request to see the median capacity for boxes shipped from SP01?
Suggest a natural way to ask for package volumes by buyer.

dev GU conversation-close
Thanks for helping the team at SP01 today!
That's everything for now. See you next shift.
No more reports, I just wanted to say I appreciate the help.
Good night and thanks for taking care of those 3 questions.
You cleared that up for us at Verde Shop, cheers.

dev GF estimate-trust
Explain why a quote for a 9 kg shipment might differ from the final invoice.
Does an estimate guarantee the price I'll pay to send a parcel to São Paulo?
Help me explain to a colleague why a historic quote is only a guide.
How reliable is a freight estimate based on just a few past deliveries?
What assumptions should I keep in mind when I budget using your suggested shipping price?
"""
