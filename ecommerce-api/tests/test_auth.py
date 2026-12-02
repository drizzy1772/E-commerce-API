
from fastapi.testclient import TestClient
import uuid
from app.main import app


TEST_EMAIL = email = f"testuser_{uuid.uuid4().hex[:8]}@test.com"
TEST_PASSWORD = "Password123"


def test_register(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    assert response.status_code == 200
    print(response.json())
    assert "email" in response.json()

    
    
def test_register_duplicate(client):


    first_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )

    
    assert first_response.status_code == 200

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )
    
    assert response.status_code == 400



def test_login(client):

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    assert register_response.status_code == 200

    response = client.post(
        "/api/v1/auth/login",
        data={
            "username": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )
    print(response.status_code, response.json())
    assert response.status_code == 200
    
    assert "access_token" in response.json()