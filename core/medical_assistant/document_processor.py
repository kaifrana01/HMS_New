def to_chunks(records):
    from langchain_core.documents import Document
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    docs = [Document(page_content=text, metadata=meta) for text, meta in records if text.strip()]
    splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120)
    return splitter.split_documents(docs)
