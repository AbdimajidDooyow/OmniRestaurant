# Known limitations

| Area | Current scope |
| --- | --- |
| Payments | USD only, with simulated cash, card, and mobile payments. The cashier can view receipts. Older cash payments lack tender and change fields. Refunds, voids, chargebacks, receipt printing, and processor integrations are outside the MVP. Item-based splits allocate whole order lines. |
| Reporting | All restaurants use Africa/Mogadishu business dates. Revenue follows payment date, including partial collections. Completed orders, average order value, and popular dishes follow settlement date. The chart shows days with collected payments. |
| Refresh and pagination | The kitchen queue polls. Reservations, menu administration, and audit activity request one page at a time. Dropdowns, the floor plan, active boards, and optional history views can fetch multiple API pages. |
| Concurrency | Restaurant-level write locks protect consistency. High-volume workloads and push updates for kitchen tickets are outside the verified scope. |
| Audit and staff provisioning | Successful operational changes record actor, action, target, and timestamp. Failed attempts, field-level diffs, and platform-admin events are outside this audit trail. Staff roles and restaurant assignments are managed outside the staff workspace. |
| Deployment | The documented Ubuntu/WSL2 configuration binds to loopback by default and uses a local CA. Backups are manual. Public hosting and managed monitoring are outside the documented setup. |
| Browser coverage | The Playwright suite covers a desktop service workflow and one mobile viewport. Broader device, browser, and accessibility coverage is outside the documented test scope. |

[Deployment guide](deployment.md) · [Verification commands](../README.md#verification)
