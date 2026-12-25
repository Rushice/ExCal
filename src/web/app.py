from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from errors import ExCalError
from web.access import AccessRules
from web.pages import expenses, month, piggy_bank, salary, subscriptions, summary
from web.rendering import error_status, render_error

ROUTERS = [
    month.router,
    expenses.router,
    summary.router,
    salary.router,
    subscriptions.router,
    piggy_bank.router,
]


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
    return render_error(request, error_status(request, error), [str(error)], error.warnings)


def _show_invalid_request(request: Request, error: RequestValidationError) -> Response:
    messages = [f"Invalid {problem['loc'][-1]}: {problem['msg']}" for problem in error.errors()]
    return render_error(request, 400, messages)


def _show_http_error(request: Request, error: HTTPException) -> Response:
    message = "There is no page at this address" if error.status_code == 404 else error.detail
    return render_error(request, error.status_code, [message])
