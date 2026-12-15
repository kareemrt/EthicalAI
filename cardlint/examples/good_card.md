---
license: apache-2.0
language:
  - en
  - es
datasets:
  - example-org/forum-comments-2025
pipeline_tag: text-classification
---

# Model Card: civility-mini

*A fictional example model card used to demonstrate cardlint.*

## Model Details

civility-mini is a 66M-parameter text classifier that flags comments likely to
break a community forum's civility rules so that a human moderator can review
them. It was developed by the Example Trust & Safety team, released in
October 2026 as version 1.2, and fine-tuned from a distilled multilingual
encoder. It outputs a probability between 0 and 1, not a decision.

## Intended Use

The model is intended to help volunteer and staff moderators of English and
Spanish discussion forums prioritise their review queue. A comment scoring
above the configured threshold is moved up the queue for a person to read.
Primary users are trained moderators working with a written policy and an
appeals process. It was validated on forum posts of up to 512 tokens.

### Out-of-Scope Use

Do not use the model to remove content or suspend accounts automatically,
to score job applicants, students or tenants, or on languages other than
English and Spanish. It has not been evaluated on voice transcripts or on
text written by children.

## Training Data

Training used 410,000 forum comments posted publicly between 2019 and 2024,
labelled by three paid annotators each (majority vote) under a written
guideline. Annotators were paid above local living wage. Comments from known
bot accounts and duplicates were removed. Spanish makes up 22% of the data and
regional dialects are under-represented, which is reflected in the results below.

## Evaluation

We evaluated on a held-out set of 40,000 comments from forums not seen in training.

| Metric | Value |
|---|---|
| ROC-AUC | 0.94 |
| Precision at 0.7 | 0.88 |
| Recall at 0.7 | 0.81 |

### Subgroup Results

False-positive rate at threshold 0.7, by the language and dialect of the comment
and by whether it mentions an identity group:

| Subgroup | False-positive rate |
|---|---|
| English (US) | 4.1% |
| English (Nigerian) | 7.9% |
| Spanish (Mexico) | 5.2% |
| Spanish (Caribbean) | 9.6% |
| Mentions an identity group | 11.3% |

Comments in under-represented dialects and comments that merely mention an
identity group are flagged nearly twice as often. This is the model's most
important known weakness.

## Bias, Risks, and Limitations

The model learns from human labels, and annotators disagreed on 14% of
examples, mostly sarcasm and reclaimed slurs. It over-flags African American
English, Nigerian English and Caribbean Spanish, and it over-flags harmless
comments that mention religion, disability or sexuality, which risks silencing
the communities a forum most wants to protect. Accuracy drops on very short
comments and on posts that quote someone else in order to criticise them.
Scores are not calibrated across forums with different norms.

## Recommendations

Keep a human in the loop for every action: the score should only reorder the
review queue. Moderators should see why a post was flagged, be able to override
the model, and users should be able to appeal. Re-run the subgroup evaluation on
your own community before launch and raise the threshold for identity-mention
comments if false positives are high.

## Privacy

Comments were public, but they can still contain personal data. Usernames,
emails and phone numbers were removed before training, and the dataset is not
redistributed. No private messages were used. Deletion requests from the source
forums are honoured in each new training run.

## Environmental Impact

Fine-tuning took 36 GPU hours on 4 NVIDIA A100 GPUs in a region with an average
grid intensity of 250 g CO2 per kWh, an estimated 3.2 kg CO2eq in total.
Inference runs on CPU.

## Contact

Report problems or harms through the issue tracker at
https://example.org/civility-mini/issues or email trust-safety@example.org.
