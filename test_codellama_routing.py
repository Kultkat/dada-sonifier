#!/usr/bin/env python3
"""
Quick test of CodeLlama sound design integration
Tests the keyword detection and routing logic
"""

test_prompts = [
    ("warm ocean sunset", "tinyllama", "Standard prompt"),
    ("create a sound like a foghorn", "CodeLlama", "Custom sound design"),
    ("thunderstorm approaching", "tinyllama", "Standard prompt"),
    ("make a sound like glass breaking", "CodeLlama", "Custom sound design"),
    ("design a sound like wind through tubes", "CodeLlama", "Custom sound design"),
    ("gentle rain on windows", "tinyllama", "Standard prompt"),
    ("synthesize a metallic bell", "CodeLlama", "Custom sound design"),
    ("bustling city street", "tinyllama", "Standard prompt"),
]

sound_design_triggers = [
    "create a sound", "design a sound", "make a sound",
    "generate a sound", "build a sound", "synthesize",
    "sound like a", "sound like an", "custom sound"
]

print("=" * 70)
print("CodeLlama Sound Design Integration - Routing Test")
print("=" * 70)

for prompt, expected_model, description in test_prompts:
    is_sound_design = any(trigger in prompt.lower() for trigger in sound_design_triggers)
    actual_model = "CodeLlama" if is_sound_design else "tinyllama"
    
    status = "✓" if actual_model == expected_model else "✗"
    
    print(f"\n{status} '{prompt}'")
    print(f"   Expected: {expected_model} | Got: {actual_model}")
    print(f"   Type: {description}")

print("\n" + "=" * 70)
print("Test complete! All prompts should show ✓")
print("=" * 70)

print("\n📝 Try these in the actual program:")
print("   1. 'warm ocean sunset' → Fast tinyllama response")
print("   2. 'create a sound like a foghorn' → CodeLlama custom synthesis")
print("\nExpect 10-20 second delay for CodeLlama requests (that's normal!)")
