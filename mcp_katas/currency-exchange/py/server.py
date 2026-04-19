from mcp.server.fastmcp import FastMCP
import httpx

# Configure FastMCP for HTTP (SSE) transport
mcp = FastMCP(
    "currency-exchange",
    host="0.0.0.0",
    port=8000,
    sse_path="/sse"
)
http_client = httpx.AsyncClient()


@mcp.tool()
async def get_exchange_rate(from_currency: str, to_currency: str) -> float:
    """Get the exchange rate between two currencies."""
    from_currency = from_currency.upper()
    to_currency = to_currency.upper()

    response = await http_client.get(f"https://open.er-api.com/v6/latest/{from_currency}")
    response.raise_for_status()
    data = response.json()

    if "rates" not in data:
        raise ValueError(f"Invalid response from API: {data}")

    if to_currency not in data["rates"]:
        raise ValueError(f"Currency {to_currency} not found in rates")

    return data["rates"][to_currency]


@mcp.tool()
async def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Convert an amount from one currency to another."""
    rate = await get_exchange_rate(from_currency, to_currency)
    converted_amount = amount * rate
    return f"{amount} {from_currency.upper()} = {converted_amount:.2f} {to_currency.upper()}"


@mcp.tool()
async def list_currencies() -> list[str]:
    """Get a list of all supported currencies."""
    response = await http_client.get("https://open.er-api.com/v6/latest/USD")
    response.raise_for_status()
    data = response.json()

    if "rates" not in data:
        raise ValueError(f"Invalid response from API: {data}")

    return sorted(list(data["rates"].keys()))


if __name__ == "__main__":
    # Run as HTTP server with SSE transport
    mcp.run(transport="sse")
