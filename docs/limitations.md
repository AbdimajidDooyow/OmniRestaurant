# Known limitations

- Local payments are simulations in USD. Receipts are available in the cashier workspace. Existing cash records from before tender tracking show the original amount and reference only. Refunds, voids, chargebacks, receipt printing and payment processors are outside the MVP. Item-based splitting allocates whole order lines.
- Reports use one shared business timezone, Africa/Mogadishu. Revenue follows payment date, while completed orders, average order value and popular dishes follow settlement date. The UI shows only days with collected payments.
- Kitchen uses polling. Reservations, menu administration and the audit table request one page at a time. Dropdowns, the floor plan and active boards assemble relevant records across pages. Cashiers and waiters can opt into history views, which still load multiple pages.
- Venue-level write locks favor consistency. Higher-volume performance and kitchen push updates would require separate work.
- Audit captures successful operational changes with actor, action, target and timestamp. Individual field diffs, failed attempts and platform-admin events have separate requirements outside this audit.
- Staff roles and venue assignment are managed outside the staff workspace. Demo credentials are publicly documented for local verification. Production secrets, staff provisioning, monitoring, HTTPS, backups and deployment remain outstanding.
- Browser verification covers Chrome desktop service and a mobile viewport. Broader device, browser and accessibility testing and the final submission materials remain outstanding.
