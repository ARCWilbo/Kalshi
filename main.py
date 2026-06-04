from kalshi_client import KalshiClient

client = KalshiClient()

# Fetch a large batch and rank by volume since bid/ask spreads
# are rarely posted on the elections API outside major events
all_markets = []
cursor = None
for _ in range(3):
    r = client.get_markets(limit=200, cursor=cursor)
    batch = r.get("markets", [])
    all_markets.extend(batch)
    cursor = r.get("cursor")
    if not cursor:
        break

top5 = sorted(
    [m for m in all_markets if float(m.get("volume_fp") or 0) > 0],
    key=lambda m: float(m.get("volume_fp", 0)),
    reverse=True,
)[:5]

print(f"\n{'TICKER':<52} {'LAST PRICE':>11} {'VOLUME':>10} {'YES ASK':>9} {'NO ASK':>9}")
print("-" * 95)
for m in top5:
    print(
        f"  {m['ticker']:<50}"
        f"  {m.get('last_price_dollars', '-'):>11}"
        f"  {float(m.get('volume_fp', 0)):>10.0f}"
        f"  {m.get('yes_ask_dollars', '-'):>9}"
        f"  {m.get('no_ask_dollars', '-'):>9}"
    )

if not top5:
    print("No markets with trading volume found.")
