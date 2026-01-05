import boto3
import json
import logging
import concurrent.futures
from datetime import datetime

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize clients globally to reduce cold start overhead
config_client = boto3.client('config')
cloudtrail_client = boto3.client('cloudtrail')
ses_client = boto3.client('ses')

SOURCE_EMAIL = "aniketmund@gmail.com"
RECIPIENT_EMAIL = "desktopaniket@gmail.com"

def get_non_compliant_resources():
    """
    Fetches all non-compliant resources from AWS Config.
    Optimized to first find non-compliant rules, then fetch details.
    """
    non_compliant_resources = []
    
    try:
        # 1. Get compliance summary for all rules
        paginator = config_client.get_paginator('describe_compliance_by_config_rule')
        non_compliant_rules = []
        
        for page in paginator.paginate(ComplianceTypes=['NON_COMPLIANT']):
            for rule in page['ComplianceByConfigRules']:
                non_compliant_rules.append(rule['ConfigRuleName'])
                
        logger.info(f"Found {len(non_compliant_rules)} non-compliant rules.")

        # 2. Get details only for non-compliant rules
        for rule_name in non_compliant_rules:
            compliance_paginator = config_client.get_paginator('get_compliance_details_by_config_rule')
            for compliance_page in compliance_paginator.paginate(
                ConfigRuleName=rule_name,
                ComplianceTypes=['NON_COMPLIANT']
            ):
                for result in compliance_page['EvaluationResults']:
                    resource_id = result['EvaluationResultIdentifier']['EvaluationResultQualifier']['ResourceId']
                    resource_type = result['EvaluationResultIdentifier']['EvaluationResultQualifier']['ResourceType']
                    
                    non_compliant_resources.append({
                        'RuleName': rule_name,
                        'ResourceId': resource_id,
                        'ResourceType': resource_type
                    })
    except Exception as e:
        logger.error(f"Error fetching non-compliant resources: {str(e)}")
        raise e

    return non_compliant_resources

def get_resource_creator(resource_id, resource_type):
    """
    Queries CloudTrail to find the creator of a resource.
    """
    try:
        response = cloudtrail_client.lookup_events(
            LookupAttributes=[
                {
                    'AttributeKey': 'ResourceName',
                    'AttributeValue': resource_id
                }
            ],
            MaxResults=50
        )
        
        events = response.get('Events', [])
        
        if not events:
            return "Unknown (No CloudTrail events found in last 90 days)"

        events.sort(key=lambda x: x['EventTime'])
        
        first_event = events[0]
        username = first_event.get('Username')
        
        if not username:
            try:
                event_detail = json.loads(first_event.get('CloudTrailEvent', '{}'))
                user_identity = event_detail.get('userIdentity', {})
                username = user_identity.get('userName') or user_identity.get('principalId') or user_identity.get('arn')
            except:
                pass
                
        return username if username else "Unknown (Could not parse username)"

    except Exception as e:
        logger.error(f"Error looking up creator for {resource_id}: {str(e)}")
        return f"Error: {str(e)}"

def send_email_report(resources):
    """
    Generates an HTML report and sends it via SES.
    """
    if not resources:
        logger.info("No non-compliant resources found. Skipping email.")
        return

    # Generate HTML Table
    table_rows = ""
    for res in resources:
        table_rows += f"""
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;">{res['RuleName']}</td>
            <td style="padding: 8px; border: 1px solid #ddd;">{res['ResourceType']}</td>
            <td style="padding: 8px; border: 1px solid #ddd;">{res['ResourceId']}</td>
            <td style="padding: 8px; border: 1px solid #ddd;">{res['Creator']}</td>
        </tr>
        """

    html_body = f"""
    <html>
    <head>
        <style>
            table {{
                font-family: Arial, sans-serif;
                border-collapse: collapse;
                width: 100%;
            }}
            th {{
                border: 1px solid #ddd;
                padding: 8px;
                padding-top: 12px;
                padding-bottom: 12px;
                text-align: left;
                background-color: #f2f2f2;
                color: black;
            }}
            tr:nth-child(even){{background-color: #f9f9f9;}}
            tr:hover {{background-color: #ddd;}}
        </style>
    </head>
    <body>
        <h2>Non-Compliant Resources Report</h2>
        <p>The following resources were found to be non-compliant with AWS Config rules:</p>
        <table>
            <tr>
                <th>Rule Name</th>
                <th>Resource Type</th>
                <th>Resource ID</th>
                <th>Creator</th>
            </tr>
            {table_rows}
        </table>
        <p>Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
    </body>
    </html>
    """

    try:
        response = ses_client.send_email(
            Source=SOURCE_EMAIL,
            Destination={
                'ToAddresses': [RECIPIENT_EMAIL]
            },
            Message={
                'Subject': {
                    'Data': f"Compliance Report - {len(resources)} Issues Found",
                    'Charset': 'UTF-8'
                },
                'Body': {
                    'Html': {
                        'Data': html_body,
                        'Charset': 'UTF-8'
                    }
                }
            }
        )
        logger.info(f"Email sent! Message ID: {response['MessageId']}")
    except Exception as e:
        logger.error(f"Error sending email: {str(e)}")

def lambda_handler(event, context):
    """
    Main Lambda entry point.
    """
    logger.info("Starting Compliance Check...")
    
    results = []
    
    try:
        # 1. Get Non-Compliant Resources
        resources = get_non_compliant_resources()
        logger.info(f"Found {len(resources)} non-compliant resources.")
        
        # 2. Find Creator for each (in parallel)
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            future_to_resource = {
                executor.submit(get_resource_creator, res['ResourceId'], res['ResourceType']): res 
                for res in resources
            }
            
            for future in concurrent.futures.as_completed(future_to_resource):
                res = future_to_resource[future]
                try:
                    creator = future.result()
                    res['Creator'] = creator
                    results.append(res)
                    logger.info(f"Resource: {res['ResourceId']}, Rule: {res['RuleName']}, Creator: {creator}")
                except Exception as exc:
                    logger.error(f"Error processing resource {res['ResourceId']}: {exc}")
                    res['Creator'] = f"Error: {exc}"
                    results.append(res)
        
        # 3. Send Email Report
        if results:
            send_email_report(results)
            
        return {
            'statusCode': 200,
            'body': json.dumps(results, default=str)
        }
        
    except Exception as e:
        logger.error(f"Lambda failed: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps(f"Error: {str(e)}")
        }
