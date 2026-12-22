from huggingface_hub import snapshot_download

model_path = snapshot_download(
    repo_id="emon5122/xray-bodypart-classifier",
    local_dir="models/xray-bodypart-classifier"
)

print("Model downloaded to:", model_path)