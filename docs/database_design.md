# Future database design

Status: deferred. MySQL is the preferred database candidate based on the owner's existing experience, but the MVP does not require persistent experiment history. No database schema, migration, credentials or integration has been implemented or verified.

## Intended future capability

If experiment history becomes a priority, users should be able to retrieve past configurations, metrics and selected fitted artifacts without retraining. The system must define ownership, retention, deletion and privacy before saving uploaded data. See [REQ-016](requirements.md#deferred-scope) and [F-014](backlog.md#f-014--experiment-history-and-persistence).

## Conceptual entities (proposed, not a finalized schema)

| Entity | Purpose | Candidate attributes |
| --- | --- | --- |
| Dataset metadata | Describe a dataset without necessarily retaining raw contents | ID, owner/session reference, name, schema, creation time, storage reference if approved |
| Experiment | Record a reproducible training request | ID, dataset reference, target, task type, split settings, state, timestamps |
| Candidate/result | Track each model/preprocessing combination | ID, experiment reference, configuration, metrics, outcome, safe failure reason |
| Model artifact | Track a fitted pipeline | ID, result reference, storage key, format/version, creation/expiry metadata |

Relations: a dataset can have multiple experiments; an experiment can have multiple candidate results; a successful result can have an associated artifact. Actual cardinalities, indexes, JSON versus normalized columns and account/session model remain open.

Store large artifacts outside relational rows unless there is a specific justified need; treat storage references as private and validate ownership. Do not persist raw user uploads by default. Choose migration tooling and ORM only when the persistence feature is approved. Use environment-based secret configuration and tested cleanup/deletion behavior.

The [current prototype](architecture.md#execution-and-analysis-data-flow) keeps uploads and executions in process memory with documented limits and deletion behavior. The proposed entities will need review if persistent history is approved.
