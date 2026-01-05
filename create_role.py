import boto3
import json
import os

ROLE_NAME = "ComplianceCheckLambdaRole"
POLICY_NAME = "ComplianceCheckLambdaPolicy"

def create_iam_role():
    iam = boto3.client('iam')
    
    # 1. Create Role
    try:
        with open('iam_policies/trust_policy.json', 'r') as f:
            trust_policy = f.read()
            
        print(f"Creating role {ROLE_NAME}...")
        role = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=trust_policy,
            Description="Role for Compliance Check Lambda"
        )
        print(f"Role created: {role['Role']['Arn']}")
    except iam.exceptions.EntityAlreadyExistsException:
        print(f"Role {ROLE_NAME} already exists.")
    except Exception as e:
        print(f"Error creating role: {e}")
        return

    # 2. Create/Put Policy
    try:
        with open('iam_policies/permissions_policy.json', 'r') as f:
            permissions_policy = f.read()
            
        print(f"Putting inline policy {POLICY_NAME} to role {ROLE_NAME}...")
        iam.put_role_policy(
            RoleName=ROLE_NAME,
            PolicyName=POLICY_NAME,
            PolicyDocument=permissions_policy
        )
        print("Policy attached successfully.")
        
    except Exception as e:
        print(f"Error attaching policy: {e}")

if __name__ == "__main__":
    create_iam_role()
