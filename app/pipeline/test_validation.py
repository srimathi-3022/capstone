import unittest
from .validation import validate_claim


class TestClaimValidation(unittest.TestCase):

    def test_valid_claim(self):
        """Test a completely valid claim"""
        claim_data = {
            "patient": {
                "patientId": "P001",
                "name": "John Doe",
                "age": "35",
                "gender": "Male",
                "phone": "1234567890",
                "address": "123 Main St"
            },
            "nominee": {
                "name": "Jane Doe",
                "relationship": "Spouse",
                "age": "32",
                "phone": "0987654321",
                "address": "123 Main St"
            },
            "policy": {
                "policyNumber": "POL123456",
                "provider": "ABC Insurance",
                "policyType": "Health"
            },
            "hospital": {
                "hospitalName": "City Hospital",
                "doctorName": "Dr. Smith",
                "admissionDate": "2024-01-15",
                "dischargeDate": "2024-01-20"
            },
            "diagnosis": {
                "primaryDiagnosis": "Diabetes",
                "secondaryDiagnosis": "Hypertension"
            },
            "billing": {
                "billAmount": "$1,500.00",
                "claimAmount": "1400"
            }
        }
        
        result = validate_claim(claim_data)
        self.assertEqual(result['status'], 'valid')
        self.assertEqual(len(result['missingFields']), 0)
        self.assertEqual(len(result['invalidFields']), 0)

    def test_incomplete_claim(self):
        """Test claim missing mandatory fields"""
        claim_data = {
            "patient": {"name": "Jane Smith"},
            "policy": {},
            "hospital": {"hospitalName": "Metro Hospital"},
            "diagnosis": {},
            "billing": {}
        }
        
        result = validate_claim(claim_data)
        self.assertEqual(result['status'], 'incomplete')
        self.assertIn('policy.policyNumber', result['missingFields'])
        self.assertIn('diagnosis.primaryDiagnosis', result['missingFields'])
        self.assertIn('billing.billAmount', result['missingFields'])

    def test_invalid_date_format(self):
        """Test invalid date formats"""
        claim_data = {
            "patient": {
                "patientId": "P002",
                "name": "Bob Wilson",
                "age": "40",
                "gender": "Male",
                "phone": "1111111111",
                "address": "456 Oak Ave"
            },
            "nominee": {
                "name": "Betty Wilson",
                "relationship": "Spouse",
                "age": "38",
                "phone": "2222222222",
                "address": "456 Oak Ave"
            },
            "policy": {
                "policyNumber": "POL789",
                "provider": "XYZ Insurance",
                "policyType": "Health"
            },
            "hospital": {
                "hospitalName": "General Hospital",
                "doctorName": "Dr. Johnson",
                "admissionDate": "15/01/2024",  # Wrong format
                "dischargeDate": "2024-01-20"
            },
            "diagnosis": {
                "primaryDiagnosis": "Heart Disease",
                "secondaryDiagnosis": "None"
            },
            "billing": {
                "billAmount": "2000",
                "claimAmount": "1800"
            }
        }
        
        result = validate_claim(claim_data)
        self.assertEqual(result['status'], 'invalid')
        self.assertIn('hospital.admissionDate', result['invalidFields'])

    def test_invalid_amount_format(self):
        """Test invalid amount formats"""
        claim_data = {
            "patient": {
                "patientId": "P003",
                "name": "Alice Brown",
                "age": "28",
                "gender": "Female",
                "phone": "3333333333",
                "address": "789 Pine St"
            },
            "nominee": {
                "name": "Alex Brown",
                "relationship": "Sibling",
                "age": "30",
                "phone": "4444444444",
                "address": "789 Pine St"
            },
            "policy": {
                "policyNumber": "POL999",
                "provider": "DEF Insurance",
                "policyType": "Health"
            },
            "hospital": {
                "hospitalName": "Regional Hospital",
                "doctorName": "Dr. Williams",
                "admissionDate": "2024-01-10",
                "dischargeDate": "2024-01-15"
            },
            "diagnosis": {
                "primaryDiagnosis": "Surgery",
                "secondaryDiagnosis": "Recovery"
            },
            "billing": {
                "billAmount": "not_a_number",
                "claimAmount": "2500"
            }
        }
        
        result = validate_claim(claim_data)
        self.assertEqual(result['status'], 'invalid')
        self.assertIn('billing.billAmount', result['invalidFields'])

    def test_discharge_before_admission(self):
        """Test logical validation - discharge before admission"""
        claim_data = {
            "patient": {
                "patientId": "P004",
                "name": "Charlie Davis",
                "age": "45",
                "gender": "Male",
                "phone": "5555555555",
                "address": "321 Elm St"
            },
            "nominee": {
                "name": "Carol Davis",
                "relationship": "Spouse",
                "age": "42",
                "phone": "6666666666",
                "address": "321 Elm St"
            },
            "policy": {
                "policyNumber": "POL555",
                "provider": "GHI Insurance",
                "policyType": "Health"
            },
            "hospital": {
                "hospitalName": "Community Hospital",
                "doctorName": "Dr. Davis",
                "admissionDate": "2024-01-20",
                "dischargeDate": "2024-01-15"  # Before admission
            },
            "diagnosis": {
                "primaryDiagnosis": "Treatment",
                "secondaryDiagnosis": "Follow-up"
            },
            "billing": {
                "billAmount": "3000",
                "claimAmount": "2800"
            }
        }
        
        result = validate_claim(claim_data)
        self.assertEqual(result['status'], 'invalid')
        self.assertIn('hospital.dischargeDate', result['invalidFields'])

    def test_currency_symbols_handled(self):
        """Test that currency symbols are properly handled"""
        claim_data = {
            "patient": {
                "patientId": "P005",
                "name": "Diana Evans",
                "age": "33",
                "gender": "Female",
                "phone": "7777777777",
                "address": "654 Maple Dr"
            },
            "nominee": {
                "name": "David Evans",
                "relationship": "Spouse",
                "age": "35",
                "phone": "8888888888",
                "address": "654 Maple Dr"
            },
            "policy": {
                "policyNumber": "POL777",
                "provider": "JKL Insurance",
                "policyType": "Health"
            },
            "hospital": {
                "hospitalName": "Private Hospital",
                "doctorName": "Dr. Evans",
                "admissionDate": "2024-01-05",
                "dischargeDate": "2024-01-08"
            },
            "diagnosis": {
                "primaryDiagnosis": "Checkup",
                "secondaryDiagnosis": "Routine"
            },
            "billing": {
                "billAmount": "₹2,500.50",
                "claimAmount": "$1,200.00"
            }
        }
        
        result = validate_claim(claim_data)
        self.assertNotIn('billing.billAmount', result['invalidFields'])
        self.assertNotIn('billing.claimAmount', result['invalidFields'])

    def test_empty_nested_dict(self):
        """Test handling of empty or None values"""
        claim_data = {
            "patient": None,
            "policy": {"policyNumber": ""},
            "hospital": {"hospitalName": "Test Hospital"},
            "diagnosis": {"primaryDiagnosis": "   "},  # Whitespace only
            "billing": {"billAmount": "1000"}
        }
        
        result = validate_claim(claim_data)
        self.assertEqual(result['status'], 'incomplete')
        self.assertIn('patient.name', result['missingFields'])
        self.assertIn('policy.policyNumber', result['missingFields'])
        self.assertIn('diagnosis.primaryDiagnosis', result['missingFields'])

    def test_comprehensive_validation_typical_claim(self):
        """Test comprehensive validation with a typical partially-filled claim like Priya Suresh"""
        claim_data = {
            "patient": {
                "patientId": "",  # Missing
                "name": "Priya Suresh", 
                "age": "",  # Missing
                "gender": "",  # Missing
                "phone": "",  # Missing
                "address": ""  # Missing
            },
            "nominee": {
                "name": "",  # Missing
                "relationship": "",  # Missing
                "age": "",  # Missing
                "phone": "",  # Missing
                "address": ""  # Missing
            },
            "policy": {
                "policyNumber": "POL123456",
                "provider": "",  # Missing
                "policyType": ""  # Missing
            },
            "hospital": {
                "hospitalName": "City Hospital",
                "doctorName": "",  # Missing
                "admissionDate": "2024-01-15",
                "dischargeDate": "2024-01-20"
            },
            "diagnosis": {
                "primaryDiagnosis": "Diabetes",
                "secondaryDiagnosis": ""  # Missing
            },
            "billing": {
                "billAmount": "INR 38,000",
                "claimAmount": ""  # Missing
            }
        }
        
        result = validate_claim(claim_data)
        
        # Should be incomplete due to many missing fields
        self.assertEqual(result['status'], 'incomplete')
        
        # Check that specific missing fields are detected
        expected_missing = [
            'patient.patientId', 'patient.age', 'patient.gender', 'patient.phone', 'patient.address',
            'nominee.name', 'nominee.relationship', 'nominee.age', 'nominee.phone', 'nominee.address',
            'policy.provider', 'policy.policyType',
            'hospital.doctorName',
            'diagnosis.secondaryDiagnosis',
            'billing.claimAmount'
        ]
        
        for field in expected_missing:
            self.assertIn(field, result['missingFields'], f"Should detect missing field: {field}")
        
        # Should have no invalid fields (formats are correct)
        self.assertEqual(len(result['invalidFields']), 0)
        
        # Should have many human readable errors
        self.assertGreater(len(result['humanReadableErrors']), 10)
        
        print(f"Status: {result['status']}")
        print(f"Missing fields count: {len(result['missingFields'])}")
        print(f"Missing fields: {result['missingFields'][:5]}...")  # Show first 5
        print(f"Processing would be: Under Review (due to incomplete status)")


if __name__ == '__main__':
    unittest.main()