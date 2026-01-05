import unittest
from unittest.mock import MagicMock, patch
import json
from datetime import datetime
import lambda_function  # Import the module to patch globals

class TestComplianceLambda(unittest.TestCase):

    @patch('lambda_function.config_client')
    def test_get_non_compliant_resources(self, mock_config):
        # Mock paginator for describe_compliance_by_config_rule
        mock_paginator_compliance_summary = MagicMock()
        mock_paginator_compliance_summary.paginate.return_value = [
            {'ComplianceByConfigRules': [{'ConfigRuleName': 'rule-1'}]}
        ]
        
        # Mock paginator for get_compliance_details
        mock_paginator_compliance_details = MagicMock()
        mock_paginator_compliance_details.paginate.return_value = [
            {
                'EvaluationResults': [
                    {
                        'EvaluationResultIdentifier': {
                            'EvaluationResultQualifier': {
                                'ResourceId': 'i-12345',
                                'ResourceType': 'AWS::EC2::Instance'
                            }
                        }
                    }
                ]
            }
        ]
        
        mock_config.get_paginator.side_effect = [mock_paginator_compliance_summary, mock_paginator_compliance_details]
        
        resources = lambda_function.get_non_compliant_resources()
        
        self.assertEqual(len(resources), 1)
        self.assertEqual(resources[0]['ResourceId'], 'i-12345')
        self.assertEqual(resources[0]['RuleName'], 'rule-1')

    @patch('lambda_function.cloudtrail_client')
    def test_get_resource_creator_found(self, mock_cloudtrail):
        mock_cloudtrail.lookup_events.return_value = {
            'Events': [
                {
                    'EventTime': datetime(2023, 1, 1),
                    'Username': 'alice'
                }
            ]
        }
        
        creator = lambda_function.get_resource_creator('i-12345', 'AWS::EC2::Instance')
        self.assertEqual(creator, 'alice')

    @patch('lambda_function.cloudtrail_client')
    def test_get_resource_creator_not_found(self, mock_cloudtrail):
        mock_cloudtrail.lookup_events.return_value = {'Events': []}
        
        creator = lambda_function.get_resource_creator('i-12345', 'AWS::EC2::Instance')
        self.assertIn("Unknown", creator)

    @patch('lambda_function.ses_client')
    def test_send_email_report(self, mock_ses):
        resources = [{'RuleName': 'rule-1', 'ResourceType': 'type', 'ResourceId': 'id', 'Creator': 'alice'}]
        lambda_function.send_email_report(resources)
        mock_ses.send_email.assert_called_once()

    @patch('lambda_function.ses_client')
    @patch('lambda_function.cloudtrail_client')
    @patch('lambda_function.config_client')
    def test_lambda_handler(self, mock_config, mock_cloudtrail, mock_ses):
        # Mock Config behavior
        mock_paginator_compliance_summary = MagicMock()
        mock_paginator_compliance_summary.paginate.return_value = [{'ComplianceByConfigRules': [{'ConfigRuleName': 'rule-1'}]}]
        
        mock_paginator_compliance_details = MagicMock()
        mock_paginator_compliance_details.paginate.return_value = [{
            'EvaluationResults': [{
                'EvaluationResultIdentifier': {
                    'EvaluationResultQualifier': {
                        'ResourceId': 'i-12345',
                        'ResourceType': 'AWS::EC2::Instance'
                    }
                }
            }]
        }]
        mock_config.get_paginator.side_effect = [mock_paginator_compliance_summary, mock_paginator_compliance_details]
        
        # Mock CloudTrail
        mock_cloudtrail.lookup_events.return_value = {
            'Events': [{'EventTime': datetime(2023, 1, 1), 'Username': 'bob'}]
        }
        
        response = lambda_function.lambda_handler({}, {})
        
        self.assertEqual(response['statusCode'], 200)
        body = json.loads(response['body'])
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]['Creator'], 'bob')
        
        # Verify email was sent
        mock_ses.send_email.assert_called_once()

if __name__ == '__main__':
    unittest.main()
