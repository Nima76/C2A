"""
Mark the top-level 'app' directory as a Python package.

Having this file ensures imports like
    from app.connector_service.caldera_client import CalderaClient
resolve correctly in all runtime contexts (e.g., Docker containers).
"""
