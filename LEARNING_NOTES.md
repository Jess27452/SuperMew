# SuperMew Learning Notes

A personal learning fork of [icey1287/SuperMew](https://github.com/icey1287/SuperMew). Original project code and attribution are retained.

## Initial setup and study

- Local development environment and Docker services: PostgreSQL, Redis, Milvus, and MinIO.
- Model provider configuration through environment variables and FastAPI startup.
- Application entry point (`backend/app.py`), application factories, routers, and middleware.
- LangChain, LangGraph, tool calling, and retrieval-augmented generation (RAG).

## Security

Keep real API keys, JWT secrets, and runtime data out of Git. Use `.env.example` as a template and keep actual values in a local `.env` file. Review staged changes before committing.

## Next steps

- Trace API requests through the agent runtime.
- Study document indexing, embeddings, retrieval, and graph state.
- Build and test an original extension to the RAG workflow.
