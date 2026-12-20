"""Dependencies shared by the endpoints."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import get_session

SessionDependency = Annotated[Session, Depends(get_session)]
