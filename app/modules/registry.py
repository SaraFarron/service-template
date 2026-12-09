from fastapi import APIRouter

# Routers of the modules in use. Each module adds an import and an entry here,
# both tagged `# module:<name>`. The remove-modules skill deletes tagged lines.
ROUTERS: list[APIRouter] = []
