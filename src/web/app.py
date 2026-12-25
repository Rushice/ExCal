from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from errors import ConfigError, DatabaseBusyError, DatabaseError, ExCalError
from web.access import AccessRules
from web.pages import month, piggy_bank, subscriptions, summary
from web.rendering import render

ROUTERS = [
    month.router,
    summary.router,
    subscriptions.router,
    piggy_bank.router,
]

# The status for each kind of ExCalError. The closest class in this list is used
ERROR_STATUSES = {
    ExCalError: 400,
    ConfigError: 500,
    DatabaseError: 500,
    DatabaseBusyError: 503,
}


def create_app() -> FastAPI:
    # FastAPI's own API pages load scripts from other sites
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(AccessRules)
    app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"))
    for router in ROUTERS:
        app.include_router(router)

    app.add_exception_handler(ExCalError, _show_excal_error)
    app.add_exception_handler(RequestValidationError, _show_invalid_request)
    app.add_exception_handler(HTTPException, _show_http_error)
    return app


def _show_excal_error(request: Request, error: ExCalError) -> Response:
    status = next(ERROR_STATUSES[kind] for kind in type(error).__mro__ if kind in ERROR_STATUSES)
    return render(
        request, "error.html", status=status, messages=[str(error)], warnings=error.warnings
    )


def _show_invalid_request(request: Request, error: RequestValidationError) -> Response:
    messages = [f"Invalid {problem['loc'][-1]}: {problem['msg']}" for problem in error.errors()]
    return render(request, "error.html", status=400, messages=messages)


def _show_http_error(request: Request, error: HTTPException) -> Response:
    message = "There is no page at this address" if error.status_code == 404 else error.detail
    return render(request, "error.html", status=error.status_code, messages=[message])
