# API request examples

Use the local demonstration credentials in the [README](../README.md). Swagger lists request schemas at http://127.0.0.1:8000/api/v1/docs/.

The PowerShell examples assume both development servers are running.

```powershell
$base = 'http://127.0.0.1:8000/api/v1/'
function Post-Omni($Path, $Body, $Headers = @{}) {
    Invoke-RestMethod -Method Post -Uri ($base + $Path) -Headers $Headers -ContentType 'application/json' -Body ($Body | ConvertTo-Json -Depth 8)
}
$session = Post-Omni 'auth/login/' @{username='demo.manager'; password='JuniperService26!'}
$auth = @{Authorization="Bearer $($session.access)"}
Invoke-RestMethod -Uri ($base + 'auth/me/') -Headers $auth
Invoke-RestMethod -Uri ($base + 'items/?search=sumac&available=true&page=1&page_size=10') -Headers $auth
$table = (Invoke-RestMethod -Uri ($base + 'tables/?status=AVAILABLE&page_size=1') -Headers $auth).results[0]
$item = (Invoke-RestMethod -Uri ($base + 'items/?search=sumac&available=true') -Headers $auth).results[0]
$visit = Post-Omni 'actions/seat/' @{table=$table.id; guest='Riley Example'; party=1} $auth
$order = Post-Omni 'actions/cart/' @{session=$visit.id; lines=@(@{item=$item.id; quantity=2; notes='Sauce on side'})} $auth
foreach ($transition in 'confirm','prepare','ready','serve') {
    Post-Omni "actions/$transition/" @{order=$order.id} $auth
}
Post-Omni 'actions/split/' @{order=$order.id; mode='equal'; count=2; discount_type='percent'; discount='5.00'} $auth
$bills = (Invoke-RestMethod -Uri ($base + "bills/?order=$($order.id)&outstanding=true") -Headers $auth).results
foreach ($bill in $bills) {
    Post-Omni 'actions/pay/' @{bill=$bill.id; amount=$bill.total; method='card'; reference=[guid]::NewGuid().ToString()} $auth
}
Invoke-RestMethod -Uri ($base + 'reports/') -Headers $auth
Post-Omni 'auth/logout/' @{refresh=$session.refresh} $auth
```

Run against demo data with an available table and sufficient stock. Each business command returns the affected record ID. A collection response has `count`, `next`, `previous` and `results`. Page size defaults to 50 and is capped at 100. Follow `next` to read subsequent pages.

- For a reservation, post `table`, `guest`, `party` and ISO-8601 `start` and `end` to `actions/reserve/`. Post its ID as `reservation` to `actions/accept/` and then `actions/seat/` within the booking window.
- For item splits, send `mode="items"` and `groups` containing arrays of order-line IDs. Include each line exactly once.
- For a partial payment, send an amount below the current outstanding balance. Use a fresh UUID for each distinct payment and check the bill balance before retrying an uncertain response.
- For historical reports, pass inclusive date values such as `reports/?start=2026-11-01&end=2026-11-30`. The date boundary is Africa/Mogadishu.
- Unauthenticated requests return 401, forbidden roles return 403, and out-of-scope record IDs return 404. Invalid data and transitions return 400 with an `errors` payload.
