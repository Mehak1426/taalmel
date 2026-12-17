"""Make ONE real Amazon Bedrock call to check model access before enabling it.

    pip install boto3
    python scripts/bedrock_smoke_test.py --region ap-south-1 --model-id <ID from the Bedrock console> --profile taalmel

Costs a fraction of a cent (about 100 output tokens). Prints the model's reply
or a plain-English explanation of the error. Never prints your credentials.
"""
from __future__ import annotations

import argparse
import sys

ADVICE = {
    "AccessDeniedException": "Your IAM user/role may not be allowed to call bedrock:InvokeModel, or this model "
                             "needs a one-time access request / use-case form in the Bedrock console for this region.",
    "ValidationException": "The model ID is probably wrong for this region. Copy the exact ID (or inference profile "
                           "ID) from Bedrock console > Model catalog / Cross-region inference.",
    "ResourceNotFoundException": "This model is not available in this region. Try another region or model.",
    "ThrottlingException": "Too many requests or a low quota. Wait a minute and try again.",
    "UnrecognizedClientException": "Your AWS credentials are invalid. Run `aws sts get-caller-identity --profile ...`.",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--model-id", required=True)
    ap.add_argument("--profile", default=None)
    args = ap.parse_args()
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        print("Install boto3 first: pip install boto3")
        return 2
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    client = session.client("bedrock-runtime")
    try:
        r = client.converse(
            modelId=args.model_id,
            messages=[{"role": "user", "content": [{"text": "एक वाक्य में किसी डांस सीखने वाले को हिंदी में प्रोत्साहित करें।"}]}],
            inferenceConfig={"maxTokens": 100, "temperature": 0.2},
        )
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "ClientError")
        print(f"FAILED: {code}\n{ADVICE.get(code, exc.response.get('Error', {}).get('Message', ''))}")
        return 1
    except BotoCoreError as exc:
        print(f"FAILED: {type(exc).__name__}: check your internet connection, region and AWS CLI setup.")
        return 1
    text = "".join(b.get("text", "") for b in r["output"]["message"]["content"])
    usage = r.get("usage", {})
    print("SUCCESS - Bedrock answered:\n" + text.strip())
    print(f"\nTokens: input {usage.get('inputTokens')}, output {usage.get('outputTokens')}")
    print(f"Use this in the SAM deploy: CoachProvider=bedrock BedrockModelId={args.model_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
