import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.db import Base, get_db
from app.main import app
from app.models import ProductCategory, Product

TEST_DB_FILE = "./test_skincare.db"
TEST_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()

    # Seed Product Categories
    cat_cleanser = ProductCategory(name="Cleanser", step_order=1, description="Cleansers")
    cat_serum = ProductCategory(name="Serum", step_order=2, description="Serums")
    cat_moisturizer = ProductCategory(name="Moisturizer", step_order=3, description="Moisturizers")
    cat_sunscreen = ProductCategory(name="Sunscreen", step_order=4, description="Sunscreens")
    db.add_all([cat_cleanser, cat_serum, cat_moisturizer, cat_sunscreen])
    db.commit()

    # Seed Standard & Adaptive Formulations
    prod1 = Product(
        category_id=cat_cleanser.id,
        name="Hydrating Gentle Cleanser",
        brand="CeraDerm",
        skin_type_suitability="all",
        price=450.0,
        description="Gentle hydrating cleanser with ceramides",
        is_active=True
    )
    prod2 = Product(
        category_id=cat_serum.id,
        name="Soothing Barrier Cica Serum",
        brand="DermaPure",
        skin_type_suitability="sensitive,dry,normal",
        price=750.0,
        description="Centella, cica and panthenol soothing barrier repair serum",
        is_active=True
    )
    prod3 = Product(
        category_id=cat_moisturizer.id,
        name="Barrier Recovery Cream",
        brand="DermaCare",
        skin_type_suitability="dry,normal,sensitive",
        price=650.0,
        description="Ceramide and lipid barrier recovery cream",
        is_active=True
    )
    prod4 = Product(
        category_id=cat_sunscreen.id,
        name="Daily Mineral Shield SPF 50",
        brand="SunSafe",
        skin_type_suitability="all",
        price=550.0,
        description="High UV photoprotection mineral sunscreen",
        is_active=True
    )
    db.add_all([prod1, prod2, prod3, prod4])
    db.commit()
    db.close()

    yield

    Base.metadata.drop_all(bind=test_engine)
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except Exception:
            pass


@pytest.fixture
def client():
    return TestClient(app)
