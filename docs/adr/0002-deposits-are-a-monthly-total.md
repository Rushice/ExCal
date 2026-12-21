# Deposits are kept as a running total for each month, and automatic deposits are removed

A deposit into the piggy bank used to be an expense in a built-in Piggy bank category, saved as its own line in the month's expenses. It was listed in `view` next to real spending, even though it is money set aside rather than spent. Each month file now keeps one `deposited` number next to `salary` instead. `excal piggybank deposit <amount>` adds to it, a negative amount takes a mistaken deposit back out, and `excal piggybank deposits set <amount>` overwrites it. Each changes the stored balance (ADR 0001) by the same amount. The month's expenses only hold spending, including piggy bank purchases, which stay expense lines with their real category.

A month's total can't go below $0, but the balance can, as it could before when a deposit was deleted.

The Piggy bank category and its budget bracket are gone, and the name is no longer reserved in `config.toml`. Automatic deposits, which were subscriptions in that category, are removed with it. This replaces the part of ADR 0001 about automatic deposits reaching the balance when their month is first saved. The stored balance part of ADR 0001 still holds.

## Consequences

- The date and description of each deposit are not kept, only the month's total. To see what was deposited when, keep it in your own notes.
- `view` shows a month's deposits as a `Piggy-banked` line under the table. Deposits have no date or category, so a view filtered by date range or category leaves them out.
- Putting money aside every month has to be done by hand with `piggybank deposit`.
