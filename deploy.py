import boto3
import sys
import zipfile
import io

def deploy(function_name):
    client = boto3.client('lambda')
    
    print(f"Deploying to function: {function_name}")
    
    # 1. Create Zip
    print("Creating deployment package...")
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.write('lambda_function.py')
    zip_buffer.seek(0)
    
    # 2. Update Function Code
    try:
        print("Updating function code...")
        client.update_function_code(
            FunctionName=function_name,
            ZipFile=zip_buffer.read()
        )
        print("Code updated successfully.")
    except Exception as e:
        print(f"Error updating code: {e}")
        return

    # 3. Update Configuration (Timeout)
    try:
        print("Updating configuration (Timeout=60s)...")
        client.update_function_configuration(
            FunctionName=function_name,
            Timeout=60,
            MemorySize=256
        )
        print("Configuration updated successfully.")
    except Exception as e:
        print(f"Error updating configuration: {e}")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 deploy.py <function_name>")
        # List functions to help the user
        try:
            client = boto3.client('lambda')
            functions = client.list_functions()
            print("\nAvailable functions:")
            for f in functions['Functions']:
                print(f" - {f['FunctionName']}")
        except:
            pass
        sys.exit(1)
        
    deploy(sys.argv[1])
