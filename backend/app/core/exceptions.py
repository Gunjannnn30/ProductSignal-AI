from fastapi import HTTPException, status


class AppError(HTTPException):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(
            status_code=status_code,
            detail={"code": code, "message": message},
        )


def not_found(resource: str) -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, "not_found", f"{resource} not found.")


def forbidden(message: str = "You do not have access to this resource.") -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, "forbidden", message)


def bad_request(message: str, code: str = "bad_request") -> AppError:
    return AppError(status.HTTP_400_BAD_REQUEST, code, message)


def conflict(message: str, code: str = "conflict") -> AppError:
    return AppError(status.HTTP_409_CONFLICT, code, message)
