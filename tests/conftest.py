from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app, hoje

HOJE = date(2026, 11, 20)


@pytest.fixture
def cliente():
    # Banco SQLite em memória, novo a cada teste, e uma data fixa.
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(bind=engine, expire_on_commit=False)

    def db_de_teste():
        with Sessao() as s:
            yield s

    app.dependency_overrides[get_db] = db_de_teste
    app.dependency_overrides[hoje] = lambda: HOJE
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
