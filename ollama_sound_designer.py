#!/usr/bin/env python3
"""
Ollama Sound Designer - Uses LLM to generate custom sound synthesis code
Creates sound generators in sounds/ directory based on Ollama's ideas
"""

import ollama
import os
import sys

def ask_ollama_for_sound_design(sound_name, description):
    """Ask Ollama/CodeLlama to design a sound synthesis algorithm"""
    
    prompt = f"""Design a Python function using the pyo audio library to synthesize this sound:

Sound Name: {sound_name}
Description: {description}

Requirements:
1. Use pyo library objects (Sine, Blit, FM, SuperSaw, Noise, Biquad, etc.)
2. Function signature: def generate_{sound_name}(freq=220, dur=2.0, mul=0.1)
3. Return a pyo audio object (not .out())
4. Include Fader envelope for smooth attack/release
5. Be creative with synthesis techniques!

Generate ONLY the Python function code, no explanations."""

    try:
        print(f"\n🤖 Asking Ollama to design '{sound_name}'...")
        response = ollama.chat(
            model="tinyllama:latest",  # Change to codellama:7b after pulling
            messages=[
                {"role": "system", "content": "You are an expert audio synthesis programmer. Generate clean, working Python code using the pyo library."},
                {"role": "user", "content": prompt}
            ]
        )
        
        code = response.message.content if hasattr(response, 'message') else str(response)
        print(f"✓ Got response ({len(code)} chars)")
        return code
    
    except Exception as e:
        print(f"✗ Error: {e}")
        return None


def extract_and_save_function(code, sound_name, output_dir="sounds"):
    """Extract function from Ollama response and save to file"""
    
    # Create sounds directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Clean up code (remove markdown markers if present)
    if "```python" in code:
        code = code.split("```python")[1].split("```")[0]
    elif "```" in code:
        code = code.split("```")[1].split("```")[0]
    
    code = code.strip()
    
    # Add imports at the top
    full_code = '''"""
Ollama-generated sound synthesis function
"""
from pyo import *
import random

''' + code + '''

# Test function
if __name__ == "__main__":
    s = Server().boot().start()
    sound = generate_''' + sound_name + '''()
    sound.out()
    s.gui(locals())
'''
    
    # Save to file
    filepath = os.path.join(output_dir, f"{sound_name}.py")
    with open(filepath, 'w') as f:
        f.write(full_code)
    
    print(f"✓ Saved to: {filepath}")
    return filepath


def batch_generate_sounds():
    """Generate a library of sounds using Ollama"""
    
    sounds_to_create = [
        ("cosmic_bell", "Ethereal metallic bell with shimmering harmonics and long decay, like temple bells in space"),
        ("forest_rain", "Gentle rain drops with natural randomness, filtering through leaves, peaceful and organic"),
        ("brass_fanfare", "Bright triumphant trumpet with rich harmonics, heroic and celebratory"),
        ("deep_drone", "Massive sub-bass drone with slow beating harmonics, rumbling and hypnotic"),
        ("crystal_chime", "High delicate chime like ice crystals, pure and sparkling with shimmer"),
        ("ocean_wave", "Rolling wave texture with filtered noise, surging and receding organically"),
        ("glitch_stutter", "Digital glitchy stutters with sharp transients, rhythmic and modern"),
        ("warm_pad", "Soft warm synth pad with slow attack, enveloping and comforting"),
    ]
    
    print("=" * 60)
    print("🎵 OLLAMA SOUND DESIGNER")
    print("=" * 60)
    print(f"Creating {len(sounds_to_create)} sounds...")
    print()
    
    results = []
    for sound_name, description in sounds_to_create:
        print(f"\n{'─' * 60}")
        print(f"🎨 Designing: {sound_name}")
        print(f"📝 Concept: {description}")
        
        code = ask_ollama_for_sound_design(sound_name, description)
        
        if code:
            try:
                filepath = extract_and_save_function(code, sound_name)
                results.append((sound_name, filepath, "✓ Success"))
            except Exception as e:
                results.append((sound_name, None, f"✗ Error: {e}"))
        else:
            results.append((sound_name, None, "✗ No response"))
        
        print()
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 GENERATION SUMMARY")
    print("=" * 60)
    for name, path, status in results:
        print(f"{status:15} {name:20} {path if path else ''}")
    
    print(f"\n✓ Generated {sum(1 for _, _, s in results if '✓' in s)}/{len(results)} sounds")
    print("\nNext steps:")
    print("1. Review generated code in sounds/ directory")
    print("2. Test sounds individually: python sounds/cosmic_bell.py")
    print("3. Integrate into generate_sound.py")


def interactive_mode():
    """Interactive sound design with Ollama"""
    print("\n🎨 Interactive Sound Designer")
    print("=" * 60)
    
    while True:
        print("\nWhat sound would you like to create?")
        sound_name = input("Sound name (or 'quit'): ").strip().lower().replace(" ", "_")
        
        if sound_name in ['quit', 'exit', 'q']:
            break
        
        description = input("Description: ").strip()
        
        if not description:
            print("Please provide a description!")
            continue
        
        code = ask_ollama_for_sound_design(sound_name, description)
        
        if code:
            print("\n" + "─" * 60)
            print("Generated Code:")
            print("─" * 60)
            print(code)
            print("─" * 60)
            
            save = input("\nSave this? (y/n): ").strip().lower()
            if save == 'y':
                filepath = extract_and_save_function(code, sound_name)
                print(f"✓ Saved! Test with: python {filepath}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Ollama Sound Designer")
    parser.add_argument("--batch", action="store_true", help="Generate batch of sounds")
    parser.add_argument("--interactive", action="store_true", help="Interactive mode")
    parser.add_argument("--model", default="tinyllama:latest", help="Ollama model to use")
    
    args = parser.parse_args()
    
    if args.batch:
        batch_generate_sounds()
    elif args.interactive:
        interactive_mode()
    else:
        print("Usage:")
        print("  python ollama_sound_designer.py --batch         # Generate batch of sounds")
        print("  python ollama_sound_designer.py --interactive   # Interactive design")
        print("\nRecommended: Install codellama first:")
        print("  ollama pull codellama:7b")
