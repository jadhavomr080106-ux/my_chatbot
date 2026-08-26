from openai import OpenAI
from pathlib import Path

client = OpenAI()

pdf_path = Path("documents") / "DC_ Module1and part of 3.pdf"

print("Creating knowledge base...")

vector_store = client.vector_stores.create(
    name="My Study Documents"
)

print("Knowledge base created.")

with open(pdf_path, "rb") as f:
    uploaded_file = client.files.create(
        file=f,
        purpose="user_data"
    )

print("PDF uploaded.")

vector_file = client.vector_stores.files.create(
    vector_store_id=vector_store.id,
    file_id=uploaded_file.id
)

print("PDF added to knowledge base.")
print("Processing PDF...")

while True:
    vector_file = client.vector_stores.files.retrieve(
        vector_store_id=vector_store.id,
        file_id=vector_file.id
    )

    if vector_file.status == "completed":
        print("\nPDF is ready!")
        print("Vector store ID:", vector_store.id)
        break

    if vector_file.status == "failed":
        print("\nPDF processing failed.")
        print(vector_file.last_error)
        break