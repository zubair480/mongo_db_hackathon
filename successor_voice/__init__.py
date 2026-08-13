"""Successor — voice + interview layer.

Owns: ElevenLabs interview agent, structured extraction, OpenRouter
validator gate, deployment voice + consent.

Does NOT own: MongoDB retrieval, the procedure state machine, schema,
or frontend. Those live behind the KnowledgeStore interface in
contracts.py and are supplied by the teammate around 1:55.
"""
