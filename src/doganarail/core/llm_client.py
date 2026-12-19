"""Interfaccia LLMClient.
Il PipelineOrchestrator la usa per inoltrare il messaggio al modello e riceverne la
risposta come semplice testo."""

from abc import ABC, abstractmethod


class LLMClient(ABC):

    @abstractmethod
    def send(self, prompt: str) -> str:
        """Invia il prompt al modello e restituisce il testo della risposta."""
