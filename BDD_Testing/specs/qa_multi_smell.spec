# Multi Smell Example
=====================

Intentionally packs several supported smells into one short spec.

## Checkout with smells
tags: qa, multi-smell

* Open "https://shop.example.com/checkout" and then enter card "4111-1111-1111-1111" and also click pay
* Check that payment worked
* If provisioning fails depending on network, escalate via https://ops.example.local/alerts and attach /var/log/payments/last.log
* The system should typically process approximately some orders and often redirect etc
