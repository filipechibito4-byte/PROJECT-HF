import pytest

from fake_comfyui import PNG


def create_image(client, **overrides):
    response = client.post("/api/images/generate", json={"prompt": "um farol ao pôr do sol", **overrides})
    assert response.status_code == 200, response.text
    return response.json()


def test_health_reports_engine_online(client):
    data = client.get("/api/health").json()
    assert data["status"] == "ok"
    assert data["local_online"] is True
    assert data["remote_online"] is False


def test_health_still_answers_when_engine_is_offline(client, comfyui):
    comfyui.online = False
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["local_online"] is False


def test_generate_image_fills_workflow_with_request(client, comfyui):
    created = create_image(
        client, negative_prompt="desfocado", width=640, height=384, steps=12, cfg=5.5, seed=42)
    assert created["status"] == "queued"
    assert created["provider"] == "comfyui_local"
    assert created["seed"] == 42

    [workflow] = comfyui.prompts
    assert workflow["4"]["inputs"]["text"] == "um farol ao pôr do sol"
    assert workflow["3"]["inputs"]["text"] == "desfocado"
    assert (workflow["9"]["inputs"]["width"], workflow["9"]["inputs"]["height"]) == (640, 384)
    sampler = workflow["6"]["inputs"]
    assert (sampler["seed"], sampler["steps"], sampler["cfg"]) == (42, 12, 5.5)


def test_generate_image_without_seed_returns_the_one_used(client, comfyui):
    created = create_image(client)
    assert comfyui.prompts[0]["6"]["inputs"]["seed"] == created["seed"]


@pytest.mark.parametrize("invalid", [{"prompt": "ab"}, {"width": 2048}, {"steps": 0}])
def test_generate_image_rejects_invalid_input(client, comfyui, invalid):
    response = client.post("/api/images/generate", json={"prompt": "um farol", **invalid})
    assert response.status_code == 422
    assert comfyui.prompts == []


def test_generate_image_returns_503_when_engine_is_offline(client, comfyui):
    comfyui.online = False
    response = client.post("/api/images/generate", json={"prompt": "um farol"})
    assert response.status_code == 503
    assert client.get("/api/generations").json()["generations"] == []


def test_model_without_workflow_returns_503(client, comfyui):
    response = client.post("/api/generations", json={"prompt": "ondas", "model": "modelo_sem_workflow"})
    assert response.status_code == 503
    assert "modelo_sem_workflow" in response.json()["detail"]
    assert comfyui.prompts == []


def test_generation_goes_from_queued_to_downloadable_image(client, comfyui):
    url = f"/api/generations/{create_image(client)['request_id']}"
    assert client.get(url).json()["status"] == "queued"
    assert client.get(f"{url}/image").status_code == 409

    comfyui.start("job-1")
    assert client.get(url).json()["status"] == "processing"

    comfyui.finish("job-1")
    done = client.get(url).json()
    assert done["status"] == "completed"

    image = client.get(done["image_url"])
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert image.content == PNG
    assert comfyui.views == [{"filename": "project_hf_1.png", "type": "output"}]


def test_engine_error_marks_generation_as_failed(client, comfyui):
    url = f"/api/generations/{create_image(client)['request_id']}"
    comfyui.finish("job-1", error=True)
    data = client.get(url).json()
    assert data["status"] == "failed"
    assert data["image_url"] is None


def test_history_lists_newest_first(client):
    first = create_image(client, prompt="primeira")
    second = create_image(client, prompt="segunda")
    listed = client.get("/api/generations").json()["generations"]
    assert [item["request_id"] for item in listed] == [second["request_id"], first["request_id"]]


def test_cancel_interrupts_engine_and_updates_history(client, comfyui):
    request_id = create_image(client)["request_id"]
    response = client.post(f"/api/generations/{request_id}/cancel")
    assert response.status_code == 200
    assert comfyui.interrupts == [{"prompt_id": "job-1"}]
    assert client.get("/api/generations").json()["generations"][0]["status"] == "canceled"


def test_unknown_generation_returns_404(client):
    assert client.get("/api/generations/nao-existe").status_code == 404
    assert client.get("/api/generations/nao-existe/image").status_code == 404
    assert client.post("/api/generations/nao-existe/cancel").status_code == 404
