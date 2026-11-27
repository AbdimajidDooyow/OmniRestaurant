# API request examples

The API is versioned under `/api/v1/`. Use Swagger UI to inspect endpoints, request schemas, and filters. [Swagger UI](http://127.0.0.1:8000/api/v1/docs/) · [OpenAPI schema](http://127.0.0.1:8000/api/v1/schema/)

## Authenticate

Run the PowerShell examples in the same session with Django running and the demo dataset seeded. The manager role can perform the whole example. [Local setup](../README.md#run-locally-on-windows) · [Demo accounts](../README.md#demo-accounts)

```powershell
$base = 'http://127.0.0.1:8000/api/v1/'
function Post-Omni($Path, $Body, $Headers = @{}) {
    Invoke-RestMethod -Method Post -Uri ($base + $Path) -Headers $Headers -ContentType 'application/json' -Body ($Body | ConvertTo-Json -Depth 8)
}

$session = Post-Omni 'auth/login/' @{ username = 'demo.manager'; password = 'OmniDemo2026!' }
$auth = @{ Authorization = "Bearer $($session.access)" }
Invoke-RestMethod -Uri ($base + 'auth/me/') -Headers $auth
```

## Seat, serve, and settle a split bill

This example creates a fictional visit and sale. It requires an available table and enough stock for two portions of the selected dish. The API rechecks availability when seating and stock when confirming.

```powershell
$now = [DateTimeOffset]::UtcNow
$start = [uri]::EscapeDataString($now.ToString('o'))
$end = [uri]::EscapeDataString($now.AddMinutes(31).ToString('o'))
$availability = Invoke-RestMethod -Uri ($base + "table-availability/?start=$start&end=$end&party=1") -Headers $auth
$table = $availability | Where-Object { $_.available -and -not $_.occupied } | Select-Object -First 1
$item = (Invoke-RestMethod -Uri ($base + 'items/?search=sumac&available=true') -Headers $auth).results |
    Select-Object -First 1
if (!$table -or !$item) { throw 'The example needs an available table and Sumac chicken.' }

$visit = Post-Omni 'actions/seat/' @{
    table = $table.table; guest = 'Riley Example'; party = 1; duration_minutes = 30
} $auth
$order = Post-Omni 'actions/cart/' @{
    session = $visit.id
    lines = @(@{ item = $item.id; quantity = 2; notes = 'Sauce on side' })
} $auth
foreach ($transition in 'confirm','prepare','ready','serve') {
    Post-Omni "actions/$transition/" @{ order = $order.id } $auth
}

Post-Omni 'actions/split/' @{
    order = $order.id; mode = 'equal'; count = 2; discount_type = 'percent'; discount = '5.00'
} $auth
$bills = (Invoke-RestMethod -Uri ($base + "bills/?order=$($order.id)&outstanding=true") -Headers $auth).results
foreach ($bill in $bills) {
    Post-Omni 'actions/pay/' @{
        bill = $bill.id; amount = $bill.total; method = 'card'; reference = [guid]::NewGuid().ToString()
    } $auth
}

Invoke-RestMethod -Uri ($base + 'reports/') -Headers $auth
Post-Omni 'auth/logout/' @{ refresh = $session.refresh } $auth
```

Each operational action returns the affected record ID. Logout blacklists the refresh token.

## Other request patterns

Paths below are relative to `/api/v1/`.

| Task | Request |
| --- | --- |
| Reserve and seat | `POST actions/reserve/` with `table`, `guest`, `party`, and ISO 8601 `start` and `end`. Pass the returned ID as `reservation` to `POST actions/accept/`, then to `POST actions/seat/` within the booking window. |
| Check availability when editing | `GET table-availability/` with URL-encoded `start` and `end`, `party`, and the `reservation` ID. The response includes capacity, conflicting windows, and the next estimated start for the requested duration. Walk-in seating defaults to a 90-minute estimate. |
| Split by item | `POST actions/split/` with `mode: "items"` and `groups` as arrays of order-line IDs. Include each line exactly once. |
| Make a partial payment or record cash | `POST actions/pay/` with an amount at or below the outstanding balance. For cash, optionally pass `tendered` at or above `amount`. The receipt reports the difference as `change`. Omitting `tendered` records exact cash. |
| Retry or retrieve a receipt | Use a new UUID per distinct payment. Retrying identical details with the same `reference` returns the original payment ID. Retrieve receipts with `GET payments/{id}/` or `GET payments/?bill={id}`. |
| Release a visit without orders | `POST actions/release/` with the active guest session ID as `session`. |
| Query historical reports | `GET reports/?start=2026-11-01&end=2026-11-07`. Dates are inclusive, with up to 366 dates through today in Africa/Mogadishu. |
| Archive or restore a catalog record | `POST items/{id}/archive/` or `POST items/{id}/restore/` without a body. Tables, categories, ingredients, modifiers, recipes, and options expose the same actions. Catalog lists accept `archived=false`, `archived=true`, or `archived=all`. Permanent deletion checks dependencies, historical references, and ingredient stock. |

## Collections and errors

- Collections include `count`, `next`, `previous`, and `results`. The default page size is 50, capped at 100. Follow `next` for subsequent pages.
- For catalog search, try `GET items/?search=sumac&available=true&page=1&page_size=10`.
- On protected endpoints, missing or invalid authentication returns `401` and forbidden roles return `403`. Unavailable resource IDs return `404`. Validation and transition failures return `400`. Error details appear under `errors`.
