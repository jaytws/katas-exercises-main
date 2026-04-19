"""
MCP Client for Currency Exchange Server (HTTP/SSE Transport)

This client connects to an HTTP-hosted MCP server and calls the tools.
"""

import asyncio
from mcp.client.session import ClientSession
from mcp.client.sse import sse_client


async def main():
    """Connect to HTTP MCP server and test tools."""

    # Connect to the SSE endpoint
    async with sse_client("http://localhost:8000/sse") as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            # Initialize the session
            await session.initialize()

            print("✅ Connected to Currency Exchange MCP Server\n")

            # Test 1: Get exchange rate
            print("📊 Test 1: Get Exchange Rate (USD → EUR)")
            result = await session.call_tool("get_exchange_rate", {
                "from_currency": "USD",
                "to_currency": "INR"
            })
            print(f"   Result: {result.content[0].text}\n")

            # Test 2: Convert currency
            print("💱 Test 2: Convert 100 USD to GBP")
            result = await session.call_tool("convert_currency", {
                "amount": 100,
                "from_currency": "USD",
                "to_currency": "INR"
            })
            print(f"   Result: {result.content[0].text}\n")

            # # Test 3: List currencies
            # print("🌍 Test 3: List All Supported Currencies")
            # result = await session.call_tool("list_currencies", {})
            # currencies = result.content[0].text
            # print(f"   Result: {len(currencies)} currencies supported\n")


if __name__ == "__main__":
    asyncio.run(main())