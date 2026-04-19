RAG: The Personal Knowledge Retriever
Overview
Build a functional, single-agent RAG (Retrieval-Augmented Generation) application. This serves as a foundational "sprint" to prepare you for the “Second Brain” Capstone by mastering Pydantic AI agents and tool-based context retrieval.
We also offer an AI assessor to help get feedback from your assignment solution. Refer to the Readme for the detailed steps to run the assessor on your assignment codebase.

Requirements
Design a single-agent system that can answer questions based on a specific local dataset (such as a meeting transcript or technical documentation). The agent must retrieve relevant context before generating a response to ensure accuracy.
The system should demonstrate the move from a basic "knowledge-less" chatbot to one that uses external data to provide grounded answers.
Ensure your code sits under a folder called “rag” in the katas-repo on your local branch. 
In Scope
Use Pydantic AI: Define a specialized agent with a clear system prompt.
Implement RAG: Create a tool (function) that the agent can call to search and retrieve relevant context  from a vector db. .
Structured Outputs: Use Pydantic models to ensure the agent returns both the final answer and the source_snippet used.
Vector db: Create embeddings from text documents, stored them in a vector database, and implemented a retriever pipeline to fetch relevant context for LLM response.
Local Data: Use a single .txt or .md file as your knowledge base.
Evals: Use LLMJudge for your evals. Additionally as a stretch goal, explore how to compute a Faithfullness metric.
Tips
For creating the embeddings, we recommend using Pydantic AI’s Local Sentence Transformers as Claude does not offer Embedding models
Recommended technologies for the vector store are: qadrant or ChromaDB, both with in-memory or filesystem storage

Out of Scope
Multi-Agent Coordination: Focus on one high-performing agent rather than a multi-agent system.
Persistent Memory: Maintaining history across multiple sessions is not required for this mini-task.