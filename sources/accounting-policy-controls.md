# Accounting policy and ledger controls

This document records the accounting rules the financial system must enforce.

## Chart of accounts

The system must keep a chart of accounts with types asset, liability, equity, income and expense.
Cash held at the broker must be recorded as an asset account. Client deposits must be recorded as a
liability to the client. Trading revenue must be recorded as an income account and fees as an
expense account.

## Posting rules

Every journal entry must have balanced debits and credits per currency. Posting an unbalanced entry
must be rejected. A posted entry must not be edited; it must be reversed with a linked reversal
entry. Idempotency references must prevent duplicate postings.

## Reconciliation

The system must provide a trial balance and must flag any account whose balance does not agree with
the independent broker statement during reconciliation.

## Controls

- Constraint: only traders and administrators may post journal entries; viewers have read-only access.
- Risk: an unbalanced posting accepted by the ledger would corrupt every report.
- Open question: should fees be capitalised into cost basis or expensed immediately?
