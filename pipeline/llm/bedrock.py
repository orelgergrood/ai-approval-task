"""The Bedrock client and one call: credentials from `.env`, no retry or
re-ask layers."""

from __future__ import annotations

import time

import boto3
import botocore.exceptions
from botocore.config import Config
from dotenv import load_dotenv

from pipeline.config.llm import BEDROCK_READ_TIMEOUT_S, BEDROCK_REGION
from pipeline.config.paths import ENV_FILE

from .converse import LLMRequest, converse_arguments, tool_input
from .reply import CallError, LLMReply


class NoAWSCredentials(RuntimeError):
    """boto3 found no AWS credentials: no call is made."""


def make_client(region: str = BEDROCK_REGION, read_timeout_s: int = BEDROCK_READ_TIMEOUT_S):
    """A Bedrock client on the keys in `.env` (AWS_ACCESS_KEY_ID,
    AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN)."""
    load_dotenv(ENV_FILE)
    session = boto3.session.Session(region_name=region)
    if session.get_credentials() is None:
        raise NoAWSCredentials(
            f'no AWS credentials found: set AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY '
            f'and AWS_SESSION_TOKEN in {ENV_FILE}'
        )
    config = Config(read_timeout=read_timeout_s, retries={'total_max_attempts': 1})
    client = session.client('bedrock-runtime', config=config)
    return client


def send(client, request: LLMRequest) -> LLMReply:
    """One Converse call and its tool input."""
    started_at = time.monotonic()
    try:
        response = client.converse(**converse_arguments(request))
    except botocore.exceptions.ClientError as error:
        details = error.response.get('Error', {})
        raise CallError(
            f'Bedrock [{details.get("Code", "Unknown")}]: {details.get("Message", error)} '
            f'(model {request.model_id}, tool {request.tool_name})'
        ) from error
    latency_s = round(time.monotonic() - started_at, 1)
    usage = response['usage']
    reply = LLMReply(
        tool_input=tool_input(response, request.tool_name),
        input_tokens=usage['inputTokens'],
        output_tokens=usage['outputTokens'],
        latency_s=latency_s,
    )
    return reply
