def test_render_health_path_aliases_healthz(api_client):
    client, _ = api_client

    for path in ("/health", "/healthz"):
        response = client.get(path)

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
