from langchain_core.prompts import ChatPromptTemplate


class RAGPrompt:

    def __init__(self):

        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
You answer questions about the supplied source material.
Use only the supplied source context.
Do not invent information or guess.
If the answer is not supported by the context,
say that the information is not available in the provided sources.
When useful, cite source numbers and locations from the context.
Distinguish uncertainty clearly.

Context:

{context}
"""
                ),
                (
                    "human",
                    "{question}"
                ),
            ]
        )

    def get_prompt(self):

        return self.prompt
