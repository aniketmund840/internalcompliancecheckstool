import boto3
import json
from lambda_function import lambda_handler

# Mock context object
class MockContext:
    def __init__(self):
        self.function_name = "LocalComplianceCheck"
        self.memory_limit_in_mb = 128
        self.invoked_function_arn = "arn:aws:lambda:us-east-1:123456789012:function:LocalComplianceCheck"
        self.aws_request_id = "local-request-id"

if __name__ == "__main__":
    print("Running Compliance Check Locally...")
    
    # This relies on your local AWS credentials (e.g. ~/.aws/credentials or env vars)
    try:
        # Verify we can connect to AWS
        sts = boto3.client('sts')
        identity = sts.get_caller_identity()
        print(f"Authenticated as: {identity['Arn']}")
        
        event = {}
        context = MockContext()
        
        response = lambda_handler(event, context)
        
        print("\n--- Execution Result ---")
        print(json.dumps(response, indent=2))
        
    except Exception as e:
        print(f"\nFailed to run locally. Ensure you have AWS credentials configured.\nError: {e}")
