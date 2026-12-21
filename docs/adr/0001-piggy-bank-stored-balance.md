# The piggy bank balance is stored, and automatic deposits reach it when their month is saved

> The parts of this decision about automatic deposits were replaced by [ADR 0002](0002-deposits-are-a-monthly-total.md), which removed automatic deposits. The stored balance still stands.

The piggy bank's balance is stored on its own rather than worked out by adding up every deposit and piggy bank purchase across all months. The piggy bank is not tied to any month, and money set aside before using ExCal has no entries to add up. Adding or deleting a deposit or piggy bank purchase updates the stored balance, and `excal piggybank set` overwrites it.

Automatic deposits are subscriptions in the Piggy bank category, so they reach the balance when their month is first saved, the same moment a subscription becomes fixed in a month. Catching up on every automatic deposit whose date has passed was rejected: ExCal has no record of where to start catching up from.

## Consequences

- The stored balance can drift from the entries, for example after restoring or hand-editing a month file, or if a month is saved but the balance is not. `excal piggybank set` is the way to correct it; don't "fix" this by deriving the balance without revisiting this decision.
- An automatic deposit in a month that is never saved never reaches the balance. Views and summaries skip months that are not saved, with a warning, so they agree with the balance.
- Deleting a deposit can make the balance negative. This is allowed; while it is negative, every piggy bank purchase is refused.
