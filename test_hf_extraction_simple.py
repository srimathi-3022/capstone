#!/usr/bin/env python3
"""
Simple test script to verify the new Hugging Face transformers-based extraction system can be imported.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_import():
    """Test that the new extraction module can be imported."""
    try:
        print("Testing import of extraction module...")
        from app.pipeline.extraction import extract_document, score_field_evidence, merge_patient_extraction
        print("✅ Successfully imported all extraction functions")
        
        # Test that the functions exist and are callable
        assert callable(extract_document), "extract_document is not callable"
        assert callable(score_field_evidence), "score_field_evidence is not callable"
        assert callable(merge_patient_extraction), "merge_patient_extraction is not callable"
        
        print("✅ All functions are callable")
        return True
        
    except ImportError as e:
        print(f"❌ Import failed: {str(e)}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        return False

def test_torch_availability():
    """Test that PyTorch is available and can detect CUDA."""
    try:
        import torch
        print(f"✅ PyTorch version: {torch.__version__}")
        print(f"CUDA available: {torch.cuda.is_available()}")
        if torch.cuda.is_available():
            print(f"CUDA device count: {torch.cuda.device_count()}")
            print(f"Current CUDA device: {torch.cuda.current_device()}")
        return True
    except ImportError:
        print("❌ PyTorch not available")
        return False

def test_transformers_availability():
    """Test that transformers library is available."""
    try:
        from transformers import AutoTokenizer, AutoModelForCausalLM
        print("✅ Transformers library available")
        return True
    except ImportError:
        print("❌ Transformers library not available")
        return False

def main():
    """Run basic availability tests."""
    print("🔍 Testing Hugging Face Transformers Integration")
    print("=" * 50)
    
    tests = [
        ("PyTorch Availability", test_torch_availability),
        ("Transformers Availability", test_transformers_availability),
        ("Module Import", test_import),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n🧪 {test_name}:")
        try:
            success = test_func()
            results.append((test_name, success))
            print(f"Result: {'✅ PASS' if success else '❌ FAIL'}")
        except Exception as e:
            print(f"❌ EXCEPTION: {str(e)}")
            results.append((test_name, False))
    
    print("\n" + "=" * 50)
    print("📊 Test Summary:")
    
    all_passed = True
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"  {test_name}: {status}")
        if not success:
            all_passed = False
    
    if all_passed:
        print("\n🎉 All tests passed! The system is ready to use.")
        print("\n📋 Next Steps:")
        print("  1. The model will download on first use (may take time)")
        print("  2. GPU acceleration will be used if CUDA is available")
        print("  3. The system will fallback to CPU if needed")
        return 0
    else:
        print("\n⚠️  Some tests failed. Please check the setup.")
        return 1

if __name__ == "__main__":
    sys.exit(main())