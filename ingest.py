from dotenv import load_dotenv
load_dotenv()
import pdfplumber
from pymongo import MongoClient
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")

import os
MONGO_URI = os.getenv("MONGO_URI")
client = MongoClient(MONGO_URI)
db = client.get_database()
collection = db["scheme_chunks"]


def embed_text(text):
    return model.encode(text).tolist()


def chunk_text(text, chunk_size=200):
    words = text.split()
    for i in range(0, len(words), chunk_size):
        yield " ".join(words[i:i + chunk_size])


def process_pdf(path, scheme_name):
    with pdfplumber.open(path) as pdf:
        for page_number, page in enumerate(pdf.pages):
            text = page.extract_text()
            if not text:
                continue

            for chunk in chunk_text(text):
                embedding = embed_text(chunk)

                document = {
                    "scheme": scheme_name,
                    "page": page_number + 1,
                    "text": chunk,
                    "embedding": embedding
                }

                collection.insert_one(document)


if __name__ == "__main__":
    process_pdf("pdfs/pm_kisan.pdf", "PM-KISAN")
    process_pdf("pdfs/pm_kusum.pdf", "PM-KUSUM")
    print("Re-ingestion Complete")
