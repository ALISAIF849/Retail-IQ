"""RetailIQ FastAPI backend.

Clean Architecture, one direction of dependency only:
    routers -> services -> repositories -> models (ORM)
Each layer talks only to the one directly below it. Pydantic schemas
(schemas/) are the DTOs crossing the router boundary; ORM models
(models/) never leave the repository layer.
"""
