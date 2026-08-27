from openai import OpenAI
from dotenv import load_dotenv


load_dotenv()
client = OpenAI(base_url="https://api.gapgpt.app/v1")
EMBED_MODEL = "text-embedding-3-large"
EMBED_DIM = 3072


def embed_texts(texts: list[str]) -> list[list[float]]:
    response = client.embeddings.create(
        model=EMBED_MODEL,
        input=texts,
    )
    return [item.embedding for item in response.data]
