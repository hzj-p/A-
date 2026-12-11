$total = 0
Get-ChildItem -Recurse -File -Filter *.py *.ts *.tsx *.js | ForEach-Object {
    try {
        $total += (Get-Content $_.FullName -Encoding Default -ErrorAction Stop).Count
    } catch {}
}
$total
