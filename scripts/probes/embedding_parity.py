"""Compare local FastEmbed vectors with Qdrant Cloud Inference vectors for the same model."""
import os
import time

import numpy as np
from dotenv import load_dotenv
from fastembed import TextEmbedding
from fastembed.common.model_description import ModelSource, PoolingType
from qdrant_client import QdrantClient, models

load_dotenv()
MODEL = "intfloat/multilingual-e5-small"
TEXT = "La pompe centrifuge doit être purgée avant le démarrage."

TextEmbedding.add_custom_model(
    model=MODEL, pooling=PoolingType.MEAN, normalization=True,
    sources=ModelSource(hf=MODEL), dim=384, model_file="onnx/model.onnx",
)
t0 = time.perf_counter()
local = TextEmbedding(MODEL)
print(f"local model load: {time.perf_counter() - t0:.1f}s")
raw, passage = (np.array(v) for v in local.embed([TEXT, f"passage: {TEXT}"]))

client = QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], cloud_inference=True)
name = "probe_parity"
if client.collection_exists(name):
    client.delete_collection(name)
client.create_collection(name, vectors_config={"dense": models.VectorParams(size=384, distance=models.Distance.COSINE)})
client.upsert(name, [models.PointStruct(id=1, vector={"dense": models.Document(text=TEXT, model=MODEL)}, payload={})])
cloud = np.array(client.retrieve(name, [1], with_vectors=True)[0].vector["dense"])
client.delete_collection(name)

cos = lambda a, b: float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
print(f"cloud vs local(raw text)        cosine = {cos(cloud, raw):.6f}")
print(f"cloud vs local('passage: '+text) cosine = {cos(cloud, passage):.6f}")
