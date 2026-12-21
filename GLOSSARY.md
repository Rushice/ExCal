# ExCal

A command-line tracker for personal expenses, compared month by month against salary and spending goals.

## Language

### Budgeting

**Expense**:
Money spent on a given date, in one category.
_Avoid_: Transaction, purchase

**Salary**:
The income recorded for one month.
_Avoid_: Income, pay

**Budget bracket**:
The group a category belongs to: needs, wants, savings, or piggy bank. Only needs, wants and savings have goals.
_Avoid_: Group, bucket

**Goal**:
The percentage of salary, after deposits, that needs or wants should stay under; savings gets the rest.
_Avoid_: Target, budget

**Remaining budget**:
Salary minus deposits and expenses for a period, leaving out piggy bank purchases; it counts as savings.
_Avoid_: Leftover, surplus

**Subscription**:
A recurring expense that is added to each month from its start date.
_Avoid_: Recurring payment

### Piggy bank

**Piggy bank**:
The single running balance of money set aside for a big future purchase, such as a trip or an expensive item. It has no target and is not tied to any month.
_Avoid_: Savings goal, fund, pot, jar

**Deposit**:
Money put into the piggy bank on a given date, either by hand or automatically each month. It is listed alongside expenses.
_Avoid_: Contribution, transfer, top-up

**Automatic deposit**:
A deposit that repeats every month from a start date, the way a subscription does.
_Avoid_: Recurring deposit, standing order

**Piggy bank purchase**:
An expense paid from the piggy bank's balance instead of the month's budget. It keeps its real category.
_Avoid_: Withdrawal
