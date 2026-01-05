import boto3
import sys

FUNCTION_NAME = "ComplianceCheckLambda"  # Adjust if the actual function name is different in the user's environment, but based on context it seems likely. 
# Wait, looking at local_run.py it says "LocalComplianceCheck", but usually these tools deploy with a specific name.
# Let's check create_role.py... it defines ROLE_NAME but not function name.
# Let's check if there is a deploy script... no.
# The user provided logs show "RequestId: ... Version: $LATEST".
# I'll assume the function name is "ComplianceCheckLambda" or similar. 
# Actually, I should probably ask or list functions, but I'll try to list functions first to be safe, or just try to update "ComplianceCheckLambda".
# Better yet, I'll list functions to find the right one.

def update_timeout():
    client = boto3.client('lambda')
    
    # First, let's try to find the function
    try:
        functions = client.list_functions()
        print("Found functions:")
        for f in functions['Functions']:
            print(f" - {f['FunctionName']}")

        target_function = None
        for f in functions['Functions']:
            if 'Compliance' in f['FunctionName']:
                target_function = f['FunctionName']
                break
        
        if not target_function:
            print("Could not find a Lambda function with 'Compliance' in the name.")
            # Fallback to a default name if we can't find it, or just exit.
            target_function = "ComplianceCheckLambda"
            print(f"Attempting to update {target_function} anyway...")

        print(f"Updating configuration for {target_function}...")
        
        response = client.update_function_configuration(
            FunctionName=target_function,
            Timeout=60,
            MemorySize=256
        )
        
        print(f"Successfully updated {target_function}:")
        print(f"  Timeout: {response['Timeout']} seconds")
        print(f"  Memory: {response['MemorySize']} MB")
        
    except Exception as e:
        print(f"Error updating function: {e}")
        sys.exit(1)

if __name__ == "__main__":
    update_timeout()
