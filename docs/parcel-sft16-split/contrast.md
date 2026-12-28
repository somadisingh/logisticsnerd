# Independent test of conversational reference decisions

[These 48 synthetic exchanges](contrast.json) test the disputed-reference classifier directly. Each family has one prior user request followed by three alternative next messages. Each branch starts from that family's original report. The three branches are never a single dialogue. No model results informed the questions or labels.

Use only the earlier request and the latest question to obtain the frozen model's focus phrase. Present those two inputs and the selected phrase to the relation model under the application's original grammar. Reserve the family and relation fields for scoring. The order in the file is shuffled.

A **continuation** needs the prior report to supply a missing detail or revise its parameters. An **independent** request specifies its own report even when it shares a place, account or time period. An **ambiguous** request leaves unresolved whether the old report applies. A missing package measurement alone does not create reference ambiguity.

## Family review

| Family | Continuation | Independent | Reason to clarify |
|---|---|---|---|
| dock-reconciliation | Fill the depot for both movements | Count outbound units for one day | The site code may belong to a different tally |
| carton-volume | Supply the missing packaged volume | Count historical deliveries at that volume | A loose measurement could belong to either carton |
| buyer-wait | Identify the account in the escalation | Count that buyer's deliveries yesterday | The account could identify a separate volume enquiry |
| route-origin | Fill the origin and retain the lane deadline | Total freight from that origin | The origin appears alongside two requests |
| freight-ledger | Raise the size cutoff in the existing totals | Networkwide delivery count above that cutoff | Handover notes disagree about inherited filters |
| promise-window | Split the on-time count by sender | Freight spend on all deliveries to the same buyer | The supplier tab may belong to the freight calculation |
| top-buyer | Reverse the order on the same weight ranking | Find the lowest freight total | An existing shortlist or a new study could be intended |
| dispatch-dates | Replace the interval on the dispatch count | Count receipts on those dates | The month and warehouse could describe either report |
| sender-reach | Regroup the distinct-customer measure | Rank sites by units shipped out | The subject of the next site analysis is unresolved |
| account-fix | Correct the buyer in the transit table | Median package weight for the corrected name | The buyer could identify another job |
| mass-band | Correct the upper mass bound | Yesterday's networkwide count | The weight could instead belong to a quote |
| sender-delay | Restrict the sender's delay to one carrier | Sum transit hours for that carrier across senders | Contradictory instructions to change or preserve the sheet |
| service-standard | Replace the promised date with a transit deadline | Mean freight by carrier into the city | Conflicting instructions about reusing this analysis |
| price-origin | Price the original carton from a named site | Price a second package with different measurements and destination | Two possible bookings share the site |
| receipt-breakdown | Select the lowest intake in the existing table | Count yesterday's intake at one depot | The ticket conflicts about revising the sheet |
| transit-extremes | Regroup the maximum transit time by city | Count late deliveries by city | A revision and a distinct count are both possible |

## Validation and limits

Using the [frozen planner](../../logistics_persistence/semantics/planner.py) and its [catalog](../../logistics_persistence/semantics/catalog.py), offline checks resolved all 16 prior selections. The first four families above await a depot, volume, buyer or origin. Each of the 16 continuation selections produced a changed and complete plan. Each independent selection produced its own complete plan without a previous selection. These are semantic checks with manually supplied selections. They do not test routing, arithmetic or model accuracy.

The 16 histories and 48 unique latest messages had a maximum number-masked word-set Jaccard similarity of 0.643 against 9,210 entries from earlier training and evaluation, and 0.50 between distinct texts within this set. Mean word counts by label were 12.19 for continuation, 12.00 for independent and 12.50 for ambiguous.

Report each class out of 16, all decisions out of 48 and fully correct families out of 16. This deliberately balanced diagnostic bypasses the routing decision that normally determines whether the classifier runs. Many ambiguous examples express uncertainty explicitly. The result cannot establish how often ambiguity arises in ordinary user traffic or whether a conversation produces the right final answer.
