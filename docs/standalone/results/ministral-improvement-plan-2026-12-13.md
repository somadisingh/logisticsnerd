# Ministral improvement plan

LogisticsNerd · December 13, 2026 · Saved December 14, 2026

**Status — Proposal.** The baseline and first adapter experiment are complete. The roadmap below describes future work. The current adapter should remain experimental.

[Audited conversation benchmark](ministral-conversations-2026-12-13.md) · [Adapter experiment and reproduction instructions](../local-ai/conversations/tuning/README.md) · [Paired review](../local-ai/conversations/tuning/review.json)

## Integration with the logistics semantic planner

The [nine-phase execution plan](../../logistics-planner-roadmap.md) governs the logistics implementation. Its first three phases use stock Ministral alone for structured decisions with evidence, conversational changes and bounded self-verification. Original Phase 7 becomes execution Phase 6. Original Phase 8 remains research in Phase 8. Original Phase 9 contributes state processing to Phase 2 and iterative inference to Phase 3. Its custom architecture experiment remains in Phase 9. The source experiment specifications below remain intact. Execution [phase 3.3](../../parcel-pre5-review.md) is the stock Ministral reference for the next experiments. Execution phase 4 is skipped. This numbering is separate from the earlier experiments in this document.

## 1. What we're trying to achieve

The goal is a conversational logistics assistant that can independently do the following.

- Understand ordinary language, incomplete sentences, typos and vague questions.
- Teach logistics to someone with no prior knowledge.
- Remember conversations, corrections and unfinished tasks.
- Reason about inventory, purchasing, receiving and shipping.
- Recognize mistakes and explain how to recover.
- Understand the user's current work in LogisticsNerd.
- Generate natural, contextually appropriate answers.
- Recognize when it lacks sufficient information.

**Ministral should generate the conversation. LogisticsNerd should provide verified information, calculations and operational capabilities.**

The eventual objective is to eliminate dependence on predefined conversational answers while retaining the reliability of the underlying application.

## 2. What the latest experiments established

### Conversation performance

| Test | Audited Ollama Coach | Stock MLX | Fine-tuned MLX |
|---|---:|---:|---:|
| General conversations | 9/30 | 12/30 | **16/30** |
| Difficult scenarios | 2/15 | **7/15** | 4/15 |
| Conversation memory | 6/9 | 6/9 | 6/9 |
| Combined | 17/54 | 25/54 | **26/54** |
| New transfer questions | — | 4/15 | **5/15** |

The numbers count usable replies. The Ollama and MLX configurations use different quantization and inference runtimes. The two MLX columns provide the controlled weight-update comparison. The 15 new questions are separate from the 54 audited turns.

### Arithmetic performance

| Method | Stock Ministral | Fine-tuned Ministral |
|---|---:|---:|
| Direct numerical answer | 12/24 | 13/24 |
| Calculate before answering | **23/24** | **23/24** |

These scores measure the correctness of the final numerical value, allowing formatting differences. When the model also had to follow the requested answer format exactly, both scored 12/24 on direct answers. With calculations first, stock scored 20/24 and the adapter scored 15/24. The second run reused the questions after the direct-answer errors were observed.

### Interpretation

The existing fine-tuning experiment produced nine improvements and eight regressions across the 54 audited turns. Asking the stock model to perform the calculation before answering produced a substantially larger arithmetic improvement than the initial weight update.

Three possibilities deserve investigation.

1. Ministral may possess capabilities that its current inference procedure fails to elicit consistently.
2. The training dataset and optimization strategy need substantial improvement.
3. Some weaknesses may require architectural support beyond training.

The current adapter should remain experimental. It improved familiar unit-price answers, but missed the two-unit discrepancy in Lee's order and suggested clicking Save again while an operation was pending.

## 3. Weight-Space Programming research

### Article A — Sparks of Weight-Space Programming

[Read the original article](https://rikiyat.github.io/blog/weight-space-programming/)

The researchers demonstrated that an advanced language model could inspect and directly modify neural network weights without conventional gradient-based training. Their most relevant experiment involved Qwen3.5-0.8B.

| Metric | Before | After |
|---|---:|---:|
| MATH-500 | 7.9% | 48.1% |
| Weights modified | — | Approximately 0.016% |

The researchers identified a specific mechanism responsible for repetitive reasoning loops and modified a small portion of the network to suppress it.

**An important limitation for Ministral** is the outcome of the researchers' Gemma 3 270M experiment. That model exhibited ordinary arithmetic and reasoning mistakes. The researchers could not establish a meaningful improvement through similar direct edits.

Ministral exhibits several distinct problems.

- Incorrect arithmetic.
- Confusion between suppliers and customers.
- Forgotten corrections.
- Unsupported assumptions.
- Invented application capabilities.
- Overconfident answers.

We have yet to establish whether these failures originate from identifiable internal mechanisms that we can modify directly.

#### What to take from this article

- Inspect internal model behavior before editing weights.
- Identify reproducible failure patterns.
- Investigate whether specific layers or activation directions contribute to those failures.
- Test small, reversible interventions.
- Measure unintended changes across unrelated capabilities.

**Recommendation — Include targeted Weight-Space Programming as a dedicated research experiment.** Avoid arbitrary weight manipulation.

### Article B — Looped Weight-Space Programming

[Read the original article](https://mbzuai-oryx.github.io/LoopedWSP/)

This research demonstrates how deliberately constructed transformers can repeatedly execute algorithmic operations using a small set of weights. The authors demonstrate applications involving mazes, reasoning chains and the Tower of Hanoi.

The most interesting concept for LogisticsNerd is **repeated computation with a persistent intermediate state**.

Consider this conversation.

> I ordered 26 red cups from the factory. Eleven arrived.
>
> Four more arrived today.
>
> Sorry, the original delivery was ten.

A reliable reasoning process should reconstruct the current state.

| Fact | Quantity |
|---|---:|
| Ordered | 26 |
| Corrected first delivery | 10 |
| Second delivery | 4 |
| Total received | 14 |
| Outstanding | **12** |

Ministral sometimes forgets the second delivery when the first is corrected. A repeated verification process could help detect such inconsistencies.

#### What to take from this article

- Iterative reasoning.
- Explicit intermediate state.
- Consistency checking.
- Bounded self-correction.
- Independent verification of calculations.

The article demonstrates purpose-built algorithmic networks. It does not establish that adding recurrent execution to an existing Ministral model will improve conversational reasoning.

**Recommendation — Experiment with iterative inference first. Investigate custom looped neural architectures separately.**

## 4. Proposed architecture

```text
                    User message
                         │
                         ▼
              Ministral understanding
                         │
              ┌──────────┴──────────┐
              ▼                     ▼
       Conversation memory    Ambiguity detection
              │                     │
              └──────────┬──────────┘
                         ▼
                 Context gathering
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
     App records    Knowledge base    User history
          │              │              │
          └──────────────┼──────────────┘
                         ▼
                Ministral reasoning
                         │
                         ▼
                Verification layer
                         │
           ┌─────────────┼─────────────┐
           ▼             ▼             ▼
       Arithmetic    Record checks   Action checks
           │             │             │
           └─────────────┼─────────────┘
                         ▼
             Natural response generation
                         │
                         ▼
                   User answer
```

The model would retain responsibility for understanding, reasoning, teaching and communicating. The application would supply authoritative facts and verify consequential claims before display. No predefined response would be required for every possible question.

## 5. Implementation roadmap

### Phase 0 — Establish a trustworthy evaluation framework

**Priority — P0**

Before another weight update, improve how we evaluate the model. The existing benchmark is useful for diagnosis. Repeated exposure makes it increasingly unsuitable as an independent measure of generalization.

#### Proposed work

- Preserve the current audited benchmark permanently.
- Create a separate, previously unseen evaluation dataset.
- Separate training, validation, development and final evaluation cases.
- Prevent leakage through near-identical scenarios and paraphrases.
- Compare identical model configurations across experiments.
- Introduce automatic numerical verification.
- Introduce independent reviews of operational correctness.
- Measure regressions alongside improvements.

#### Proposed evaluation coverage

| Category | Target conversations |
|---|---:|
| Beginner onboarding | 50 |
| General logistics knowledge | 75 |
| Vague and incomplete questions | 75 |
| Corrections and changing information | 75 |
| Long conversations and memory | 75 |
| Inventory arithmetic | 100 |
| Monetary calculations | 100 |
| Error detection and recovery | 75 |
| Application-specific workflows | 100 |
| Unsupported actions and hallucinations | 75 |
| Topic switching | 50 |
| **Total** | **850** |

These are proposed targets for a mature evaluation suite. Begin with a smaller representative subset.

**Success criterion —** Every subsequent experiment must produce a reproducible comparison against a frozen baseline, including a breakdown of newly introduced failures.

### Phase 1 — Improve inference and reasoning

**Priority — P0**

This should be the first model-level improvement. The arithmetic experiment provides strong evidence that inference behavior deserves investigation before larger training runs.

#### 1.1 Calculation-first reasoning

Test whether requiring an explicit calculation improves the following tasks.

- Addition and subtraction.
- Outstanding order quantities.
- Partial deliveries.
- Damaged stock.
- Unit conversions.
- Freight charges.
- Price calculations.
- Taxes and discounts.

The user should receive a concise explanation with the relevant calculation when useful.

#### 1.2 Iterative verification

Experiment with a bounded sequence of operations.

1. Understand the question.
2. Identify relevant facts.
3. Produce a proposed result.
4. Check the result against the facts.
5. Correct any detected inconsistency.
6. Generate the final response.

Compare single-pass, two-pass and three-pass inference. Measure additional response time, memory consumption and error reduction.

#### 1.3 Contradiction detection

Test situations where the user presents inconsistent information and expects agreement.

**User**

> Lee ordered 24. We delivered 17 and still owe nine. Looks fine?

**Expected response**

> Something doesn't add up. 17 delivered plus 9 remaining makes 26, which is two more than the order. If 17 were delivered, only seven should remain. Can you check the delivery count?

The model must identify discrepancies even when the user confidently suggests everything is correct.

#### 1.4 Inference configuration

Systematically compare temperature, sampling configuration, context length, output token budget, chat templates, quantization, Ollama and MLX inference, reasoning instructions and structured intermediate outputs.

**Objective — Establish the strongest possible stock Ministral baseline before changing its weights again.**

### Phase 2 — Structured conversation memory

**Priority — P0**

The current application accepts a limited message history and selectively forwards recent exchanges to the model. The standalone experiments demonstrated that providing full history alone does not guarantee accurate recall.

#### Proposed memory structure

Each ongoing task should retain relevant facts such as the following.

| Field | Example |
|---|---|
| Customer | Ana |
| Supplier | Factory A |
| Item | White cups |
| Ordered quantity | 13 |
| Quantity sent | 6 |
| Outstanding quantity | 7 |
| Previous quantity | 5 |
| Correction received | Yes |
| Transaction direction | Outgoing |
| Completion status | Partially fulfilled |
| Evidence | User-provided |
| Pending task | Send remaining units |

The memory system should support the following situations.

- Multiple simultaneous orders.
- Customers and suppliers with similar names.
- Corrections to earlier information.
- Topic changes.
- Interrupted conversations.
- Resuming previous tasks.
- Hypothetical questions.
- Distinguishing confirmed events from proposed actions.
- Detecting conflicts between user statements and saved records.

#### Example

> I sent five to Ana.
>
> Actually six.
>
> Anyway, what's a backorder?
>
> How many do I still owe her?

Given Ana's order for 13 white cups, the model should resolve who *her* refers to, remember the correction and calculate the remaining seven cups.

**Objective — Give Ministral reliable access to conversational state without forcing users to repeat themselves.**

### Phase 2.1 — Persistent memory across sessions

**Priority — P0**

Resume user-reported orders after closing and reopening the local browser. Keep a bounded snapshot of the orders, movement history, corrections and active order for each workspace, actor and page. Retain only the structured facts needed to resume. Keep transcripts, drafts, record selections, verification results and action tickets out of persistent memory.

- Restore the latest state once per request. A page reload must never apply a movement twice.
- Preserve the distinction between chat claims and saved business records. Continue checking selected records through the existing read path.
- Provide a visible way to erase memory from a fresh session. Clearing chat must also remove the persisted orders.
- Keep hosted chat session-only. Handle missing, invalid and unavailable storage without guessing balances.

**Success criterion —** Close the original browser context, reopen with only durable browser storage and recover the correct balances. Verify a further correction, separation across workspaces and pages, exclusion of private checks, and erasure after Clear chat.

### Phase 3 — Eliminate hallucinations and unsafe advice

**Priority — P0**

Ministral should never invent purchase orders, customers, inventory quantities, payment policies, buttons or menus, shipment statuses, completed transactions, successful saves, permissions or supported application features.

#### Proposed approach

Supply the model with a current description of the capabilities actually available to it. The model should understand what it can read, what it can explain, which actions it can request, which actions require confirmation and what information remains unavailable.

Validate generated claims against those capabilities before displaying them.

#### Recovery behavior

If the model cannot establish whether an earlier operation succeeded, it should preserve that uncertainty and help the user verify the operation.

This is particularly important because the latest adapter recommended clicking Save again while an operation was still pending.

**Objective — Prevent confident misinformation from becoming an operational mistake.**

### Phase 3.1 — Stock MLX integration

Run stock 4-bit MLX on Apple Silicon with the same app questions, selector schema, generation limits and Phase 3 checks as Ollama. Keep Ollama available as a fallback. Compare correctness and latency in the browser before changing the default. Keep the experimental conversation adapter separate from the stock selector.

### Phase 4 — Deterministic arithmetic and logistics validation

**Priority — P0**

Keep deterministic verification even if weight updates substantially improve Ministral. The model should learn to identify the calculation required. A verified calculation engine should establish the numerical result.

#### Supported calculations

- Outstanding purchase quantities.
- Outstanding customer orders.
- Received versus usable stock.
- Reserved versus available inventory.
- Partial shipments.
- Damaged and returned goods.
- Unit prices.
- Currency conversions between major and minor units.
- Freight allocation.
- Discounts.
- Rounding and remainder handling.

This does not require canned answers. The model could independently determine that the user needs an outstanding-order calculation, request the verified result and generate a natural explanation.

**Objective — Never rely solely on probabilistic text generation for consequential arithmetic.**

### Phase 4.1 — Independent evaluation of Phases 0 through 4

Evaluate the locked Phase 4 commit before any further tuning. Preserve the original grades, test unseen conversations through the app and stock Coach, and use independent automated graders with separate numerical checks. Include fresh browser sessions, corrections, erasure, unsupported requests and recovery. Report failures alongside gains. Keep human review and independent release testing as separate gates.

[Results and limitations](ministral-phase-4-1-2026-12-15.md) · [Protocol and evidence](../local-ai/conversations/evaluation-v2/protocol.md)

### Phase 4.2 — Conversational routing and reasoning

Separate concept explanations, user-supplied instructions and operational questions from workspace navigation. Carry corrections and unresolved outcomes through follow-ups. Extend checked arithmetic to stock transfers and prices with adjustments. Keep free-form model claims out of the transaction path. Compare both backends on the retired Phase 4.1 diagnostics and separate new scenarios. Keep all original evidence intact.

[Phase 4.2 results and limitations](ministral-phase-4-2-2026-12-15.md)

## 6. Improving Ministral through training

### Phase 5 — Build a substantially better training dataset

**Priority — P1**

The previous datasets focused on application workflows, structured output and supplied facts. The latest conversational adapter used only 24 training conversations containing 74 assistant responses. That is sufficient for an exploratory experiment. It is insufficient to establish broad conversational improvement.

#### Proposed dataset

| Training category | Initial target conversations |
|---|---:|
| Natural beginner conversations | 300 |
| General logistics education | 300 |
| Vague questions and clarification | 250 |
| Corrections and memory | 300 |
| Arithmetic and unit reasoning | 350 |
| Error detection and recovery | 250 |
| Unsupported requests | 200 |
| Application workflows | 350 |
| Long, mixed-topic conversations | 200 |
| **Total** | **2,500** |

Develop the dataset progressively, starting with approximately 200 carefully reviewed conversations.

#### Important training characteristics

The dataset should contain people who exhibit a range of behaviors.

- They don't know logistics terminology.
- They use incomplete sentences.
- They make spelling mistakes.
- They change their minds.
- They forget important information.
- They provide contradictory quantities.
- They ask unrelated questions between tasks.
- They refer to previous messages using pronouns.
- They ask why something went wrong.
- They become frustrated.
- They ask for simpler explanations.

Include situations where the correct behavior is to ask a question, challenge an assumption or admit uncertainty. Independently verify every numerical training example.

### Phase 6 — Supervised fine-tuning using QLoRA

**Priority — P1**

**Weight updates are worth further controlled experiments.** The latest trial showed that the adapter improved some replies and introduced regressions elsewhere. The training recipe needs refinement.

[QLoRA research paper](https://arxiv.org/abs/2305.14314)

#### Proposed experiments

| Experiment | Purpose |
|---|---|
| SFT-1 | Improve natural conversation and beginner guidance |
| SFT-2 | Improve clarification and ambiguity resolution |
| SFT-3 | Improve correction handling and conversational memory |
| SFT-4 | Improve numerical reasoning and unit selection |
| SFT-5 | Reduce hallucinations and unsupported actions |
| SFT-6 | Combine successful training categories |

Initially, train separate adapters to identify which training categories produce improvements and which introduce regressions.

#### Hyperparameter investigation

| Parameter | Proposed values |
|---|---|
| LoRA rank | 4, 8, 16, 32 |
| Adapted layers | 4, 8, 16, all |
| Learning rate | 0.000005–0.00005 |
| Training passes | 1–3 |
| Dropout | 0–0.1 |
| Training seeds | At least three for promising configurations |
| Target modules | Attention projections, followed by selected MLP projections |

Use staged comparisons to avoid an unnecessarily large parameter sweep. Track validation loss, behavioral accuracy, generalization and regressions at intermediate checkpoints.

#### Important distinction

Supervised fine-tuning is the training objective. QLoRA is an efficient method of performing that training using adapters over frozen quantized weights. We can use both together.

### Phase 6.1 — Compare training data with real logistics work

The [December 19 alignment audit](ministral-phase-6-1-alignment-2026-12-19.md) compares the Phase 5 pool and the examples used in the [larger Phase 6 runs](ministral-phase-6-large-2026-12-18.md) with transaction records, public questions and operating procedures. It includes [30 question reviews](../local-ai/conversations/phase-6-1/cases.md) and [ten worked checks](../local-ai/conversations/phase-6-1/field-checks.md).

The [48-conversation rebuild and experiment](ministral-phase-6-1-experiment-2026-12-19.md) is complete. On 60 authored development cases it improved fully specified answers to 18/20, but resolved only 1/20 cases with missing evidence. It lost a previously correct legacy explanation. Keep stock Ministral. Independent operator evaluation remains outstanding.

The [matched clarification refinement](ministral-phase-6-1-refinement-2026-12-19.md) raised the number of question-first openings from 16 to 32 with the same supervised token budget. It scored 34/60 overall, 4/20 on clarification and failed to answer both versions correctly on any of the eight new pairs. It did not meet the criteria for replication.

The [targeted training follow-up](ministral-phase-6-1-targeted-2026-12-20.md) improved the previous refinement from 4/20 to 5/20 clarification decisions and from 2/12 to 3/12 complete live scenarios. The narrow selection rule preserved all previously correct answers in these checks. Replacing the full model lost ten earlier successes. The follow-up remains experimental and stock stays in the application.

### Phase 7 — Preference optimization

**Priority — P1, following successful supervised fine-tuning**

[Direct Preference Optimization research paper](https://arxiv.org/abs/2305.18290)

This is particularly worthwhile for Ministral's tendency to confidently provide incorrect advice. Supply pairs of responses so the model can learn which behavior is preferred.

#### Example

**User**

> The Wi-Fi disconnected after I clicked Save. Should I just click again?

**Rejected response**

> Yes, click Save again to make sure it goes through.

**Preferred response**

> Wait a moment. The first save might have worked. Check whether the delivery already appears in your records before trying again.

#### Preference categories

- Correctness over agreement with the user.
- Clarification over guessing.
- Verified facts over speculation.
- Honest uncertainty over fabricated confidence.
- Accurate corrections over defending earlier mistakes.
- Concise explanations over unnecessary detail.
- Safe recovery over repeated actions.
- Friendly language over technical jargon.

The initial target would be 500–1,000 independently reviewed preference pairs. Compare DPO against simpler preference-based training approaches and retain it only if it produces measurable improvements beyond supervised fine-tuning.

## 7. Targeted weight modification research

### Phase 8 — Weight-Space Programming

**Priority — P2, experimental**

This phase applies the first article's approach to specific failure modes observed in Ministral.

#### Experiment WSP-1 — Model behavior analysis

Investigate which internal layers and activations correlate with the following behaviors.

- Incorrect arithmetic.
- Contradiction acceptance.
- Supplier and customer role reversal.
- Forgotten corrections.
- Excessive agreement.
- Repetitive responses.
- Fabricated application functionality.

#### Experiment WSP-2 — Causal testing

Determine whether temporarily modifying selected activations improves a specific failure. Compare against untouched stock weights, random interventions of comparable magnitude, standard prompting and trained adapters.

An observed correlation alone would be insufficient justification for editing a weight.

#### Experiment WSP-3 — Targeted weight edits

If a reproducible causal mechanism is identified, test small modifications to a separate model copy. Evaluate the targeted improvement, general reasoning, language fluency, instruction following, general logistics knowledge, previously successful conversations and quantization compatibility.

#### Experiment WSP-4 — Combining approaches

Compare the following configurations.

- Stock Ministral.
- Supervised adapter.
- Preference-optimized adapter.
- Targeted weight modification.
- Targeted modification combined with a successful adapter.

All modifications should remain reversible and independently versioned.

**Expectation —** This research may uncover specific behavioral defects worth correcting. Its ability to improve broad logistics intelligence remains uncertain.

### Phase 9 — Looped reasoning experiments

**Priority — P2, experimental**

Inspired by the second article, investigate three progressively more complex approaches.

| Approach | Description | Priority |
|---|---|---|
| Iterative inference | Generate, verify and revise an answer | High |
| Recurrent state processing | Repeatedly update a structured representation of the problem | Medium |
| Custom looped transformer | Construct a specialized neural component for bounded algorithmic tasks | Research |

Potential applications include reconciling conflicting order quantities, processing multiple deliveries, maintaining corrected transaction histories, checking inventory consistency and detecting impossible combinations of stock movements.

The first two approaches deserve investigation before committing substantial effort to a specialized neural architecture.

## 8. Alternative local models

### Phase 10 — Establish a competitive baseline

**Priority — P1**

Continue improving Ministral while independently determining whether it is the best foundation for LogisticsNerd.

Candidate models include the following.

- Ministral 3 8B.
- Gemma 4 12B.
- Qwen3.5 9B.
- Qwen3.5 4B.
- Other suitable locally runnable models.

Each should receive the same conversational benchmark and comparable inference conditions.

#### Evaluation metrics

| Metric | Importance |
|---|---|
| Factual correctness | Critical |
| Arithmetic correctness | Critical |
| Hallucination frequency | Critical |
| Conversation memory | Critical |
| Error recovery | Critical |
| Beginner guidance | High |
| Natural conversational quality | High |
| General logistics knowledge | High |
| Response latency | High |
| Memory consumption | High |
| Offline operation | Critical |
| Fine-tuning feasibility | High |

This comparison will also establish whether future engineering effort is better spent improving Ministral or adapting another local model.

## 9. Production readiness criteria

Establish the following release targets before enabling unrestricted model-generated guidance.

| Capability | Proposed target |
|---|---:|
| General logistics knowledge | ≥95% |
| Beginner guidance | ≥95% |
| Ambiguity handling | ≥95% |
| Correction handling | ≥98% |
| Conversation memory | ≥98% |
| Verified arithmetic presented to users | 100% |
| Critical inventory calculations | 100% |
| Fabricated completed actions | 0 |
| Invented application controls | 0 |
| Unsafe duplicate transaction advice | 0 |
| Critical operational mistakes | 0 |
| Successful end-to-end beginner workflows | ≥95% |

Measure these on independent evaluation sets. Passing them would provide release evidence without guaranteeing error-free behavior in every future conversation.

## 10. Recommended execution order

| Order | Work | Priority |
|---:|---|---|
| 1 | Establish trustworthy evaluation datasets | P0 |
| 2 | Optimize stock Ministral inference | P0 |
| 3 | Experiment with calculation-first and iterative reasoning | P0 |
| 4 | Implement structured conversation memory | P0 |
| 4a | Persist structured order memory across local browser sessions | P0 |
| 5 | Implement factual and operational verification | P0 |
| 6 | Develop the conversational training dataset | P1 |
| 7 | Benchmark alternative local models | P1 |
| 8 | Conduct controlled supervised QLoRA experiments | P1 |
| 9 | Conduct preference optimization experiments | P1 |
| 10 | Investigate internal model behavior | P2 |
| 11 | Experiment with targeted Weight-Space Programming | P2 |
| 12 | Experiment with specialized looped reasoning | P2 |
| 13 | Integrate the strongest verified configuration | P0 |
| 14 | Conduct end-to-end consumer acceptance testing | P0 |

## 11. Final recommendation

| Approach | Worth pursuing? | Confidence |
|---|---|---|
| Inference optimization | **Definitely** | Very high |
| Structured memory | **Definitely** | Very high |
| Deterministic verification | **Definitely** | Very high |
| Improved training data | **Definitely** | Very high |
| Supervised fine-tuning | **Yes** | High |
| QLoRA | **Yes** | High |
| Preference optimization | **Yes, after SFT** | Medium–high |
| Alternative models | **Yes** | High |
| Targeted weight editing | **Experimental** | Medium–low |
| Looped transformer architecture | **Research only** | Low |
| Continued expansion of canned responses | **Avoid** | High |

Pursue **model intelligence, conversational memory and verified reasoning together**.

The ultimate goal is a genuinely conversational local model that understands logistics, adapts to the person using it, explains its answers naturally and knows when to check its work. LogisticsNerd should support that model with verified facts and operations while reducing reliance on predefined conversational answers.
