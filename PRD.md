# PRD — Payment & Ledger System
Status: proposed product requirements for a personal engineering demo. Not a real-money product.

## Problem and users
Backend engineers need to see what the ledger does under concurrent requests, repeated submission, or loss of a provider response. The user of the demo can submit simulated operations and inspect balances and reconciliations.

## Scope
Wallets, internal transfers, simulated payouts, an immutable double-entry ledger, idempotency, durable outbox, recovery and an audit trail. No real card data, live settlement, or compliance certification.

## Acceptance criteria
- Two concurrent calls with the same idempotency key and payload produce one transfer and identical outcomes; a different payload is rejected for the reused key.
- Each journal entry balances by currency. Available balances never become negative. Terminal payouts cannot be applied twice.
- A simulated provider timeout preserves the reservation. Recovery either confirms or releases it, and reconciliation identifies discrepancies.
- An operator can demonstrate the above from a clean seed with only synthetic data.

## Before external exposure
Document the TLS termination boundary, endpoint-specific request limits and credential handling; prove least-privilege separation for app, worker and migrations. Any deployment receiving real payments is out of scope.
