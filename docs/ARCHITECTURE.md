# Phase — Finance Architecture

Core accounting entities:
- Account
- JournalEntry
- JournalLine
- CashAccount
- BankAccount

A journal is valid only when:
sum(debits) == sum(credits) > 0

Posting is represented by the `posted` status. Downstream modules should use the accounting service rather than writing journal rows directly.
