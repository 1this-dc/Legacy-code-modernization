"""MCP surface for the Legacy Code Modernization Engine.

The deterministic core lives in ``xray.*``; this package only adds transport,
schema and safety policy. Keeping the split means the appliance can run the
pipeline with no MCP dependency installed. Import ``xray.mcp.server`` (which
requires the ``mcp`` extra) only when a server is actually being built.
"""
