import os
import re
import shutil
from pathlib import Path
from typing import Dict, Optional


def normalize_club_name(name: str) -> str:
    """
    Normalize club name for matching.
    Removes special characters, converts to lowercase, handles spaces/underscores.
    """
    # Remove prefixes like "CFF:", "In-Shape:", etc.
    name = re.sub(r'^(CFF|In-Shape):\s*', '', name, flags=re.IGNORECASE)
    
    # Convert to lowercase and replace underscores/hyphens with spaces
    name = name.lower().replace('_', ' ').replace('-', ' ')
    
    # Remove state names and zip codes (e.g., "california 95355")
    name = re.sub(r'\s+california\s+\d+', '', name)
    name = re.sub(r'\s+ca\s+\d+', '', name)
    
    # Normalize multiple spaces to single space
    name = re.sub(r'\s+', ' ', name).strip()
    
    return name


def extract_club_name_from_txt(filepath: Path) -> str:
    """Extract club name from text file name."""
    # Get filename without extension
    filename = filepath.stem
    
    # Remove prefix (CFF__ or In-Shape__)
    club_name = re.sub(r'^(CFF__|In-Shape__)', '', filename)
    
    # Replace underscores with spaces
    club_name = club_name.replace('_', ' ')
    
    return club_name


def extract_club_name_from_md(filepath: Path) -> str:
    """Extract club name from markdown file name."""
    # Get filename without extension
    filename = filepath.stem
    
    # Remove prefix and suffix
    filename = re.sub(r'^www\.inshape\.com_gyms_', '', filename)
    filename = re.sub(r'_clean$', '', filename)
    
    # Remove state and zip code patterns
    filename = re.sub(r'-california-\d+', '', filename)
    filename = re.sub(r'-ca-\d+', '', filename)
    
    # Replace hyphens and underscores with spaces
    filename = filename.replace('-', ' ').replace('_', ' ')
    
    return filename


def read_pricing_content_from_txt(filepath: Path) -> Optional[str]:
    """Read pricing content from text file (lines 4-22: Member Type through Availability)."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Extract content from "Member Type:" through "Availability:" section
        # This captures everything after "Pricing Details:" heading
        match = re.search(r'Member Type:.*?(?=\n\s*$|\Z)', content, re.DOTALL)
        if match:
            pricing_content = match.group(0).strip()
            return pricing_content
        
        return None
    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return None


def replace_pricing_section_in_md(md_filepath: Path, new_pricing_content: str, club_name: str) -> bool:
    """Replace the pricing content section in markdown file."""
    try:
        with open(md_filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Pattern to find the pricing content block:
        # Starts with "Member Type:" and ends with the Availability line
        # This matches the exact pattern from lines 4-22 in the text files
        pattern = r'Member Type:.*?(?:SILVER SNEAKERS|Insurance Availability):.*?(?:available|not available).*?(?:\n(?:Peer Fit|PeerFit):.*?(?:available|not available).*?)?(?=\n\n|\n\[Get Started\]|\Z)'
        
        match = re.search(pattern, content, re.DOTALL)
        if match:
            # Replace the old pricing content with new content
            new_content = content.replace(match.group(0), new_pricing_content)
            
            # Write back to file
            with open(md_filepath, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            return True
        else:
            print(f"  [!] Could not find pricing content pattern in file")
            return False
    
    except Exception as e:
        print(f"Error processing {md_filepath}: {e}")
        return False


def build_club_mapping(txt_dir: Path, md_dir: Path) -> Dict[Path, list]:
    """Build mapping between text files and markdown files based on club names.
    Returns a dictionary where each text file can map to multiple markdown files."""
    mapping = {}
    
    # Special case mappings for files with different naming conventions
    special_mappings = {
        'sports complex': 'rocklin east',
        'east arden': 'carmichael arden',
        'madison': 'madison i 80',
        'sunrise': 'sunrise hwy 50',
        'modesto mchenry': 'modesto mchenry north',
        'suisun': 'suisun city',
        'turlock': 'turlock monte vista',
        'vallejo lincoln rd': 'vallejo lincoln road',
        'victorville': 'victorville north',
        'visalia mooney': 'visalia mooney north',
    }
    
    # Special case: one text file maps to multiple MD files
    multi_mappings = {
        'midtown': ['midtown', 'downtown'],  # Midtown content goes to both files
    }
    
    # Get all text files
    txt_files = list(txt_dir.glob('*.txt'))
    md_files = list(md_dir.glob('*_clean.md'))
    
    # Create normalized name to file mapping for markdown files
    md_name_map = {}
    for md_file in md_files:
        club_name = extract_club_name_from_md(md_file)
        normalized = normalize_club_name(club_name)
        md_name_map[normalized] = md_file
    
    # Match text files to markdown files
    for txt_file in txt_files:
        club_name = extract_club_name_from_txt(txt_file)
        normalized = normalize_club_name(club_name)
        
        # Check for multi-mappings first (one-to-many)
        if normalized in multi_mappings:
            md_file_list = []
            for target_name in multi_mappings[normalized]:
                if target_name in md_name_map:
                    md_file_list.append(md_name_map[target_name])
                else:
                    print(f"Warning: Multi-mapping target '{target_name}' not found for {txt_file.name}")
            if md_file_list:
                mapping[txt_file] = md_file_list
        # Check for direct match
        elif normalized in md_name_map:
            mapping[txt_file] = [md_name_map[normalized]]
        # Check for special case mappings
        elif normalized in special_mappings:
            special_normalized = special_mappings[normalized]
            if special_normalized in md_name_map:
                mapping[txt_file] = [md_name_map[special_normalized]]
            else:
                print(f"Warning: No matching MD file found for {txt_file.name} (normalized: '{normalized}', special: '{special_normalized}')")
        else:
            print(f"Warning: No matching MD file found for {txt_file.name} (normalized: '{normalized}')")
    
    return mapping


def main():
    """Main function to process all club files."""
    # Set up directories
    project_dir = Path(__file__).parent
    txt_dir = project_dir / 'club_files'
    md_dir = project_dir / 'ISF locations'
    updated_dir = project_dir / 'updated'
    
    # Validate directories exist
    if not txt_dir.exists():
        print(f"Error: Directory not found: {txt_dir}")
        return
    
    if not md_dir.exists():
        print(f"Error: Directory not found: {md_dir}")
        return
    
    # Create updated directory if it doesn't exist
    updated_dir.mkdir(exist_ok=True)
    print(f"Output directory: {updated_dir}")
    
    # Build mapping
    print("\nBuilding club file mappings...")
    mapping = build_club_mapping(txt_dir, md_dir)
    
    print(f"\nFound {len(mapping)} matching club pairs")
    print("-" * 60)
    
    # Process each pair (text file can map to multiple MD files)
    success_count = 0
    failed_count = 0
    total_files_processed = 0
    
    for txt_file, md_files in mapping.items():
        club_name = extract_club_name_from_txt(txt_file)
        print(f"\nProcessing: {club_name}")
        print(f"  TXT: {txt_file.name}")
        
        # Read pricing content from text file once
        pricing_content = read_pricing_content_from_txt(txt_file)
        
        if not pricing_content:
            print(f"  [X] Failed to read pricing content")
            failed_count += len(md_files)
            continue
        
        # Process each markdown file associated with this text file
        for md_file in md_files:
            print(f"  MD:  {md_file.name}")
            total_files_processed += 1
            
            # Copy markdown file to updated directory
            updated_md_file = updated_dir / md_file.name
            try:
                shutil.copy2(md_file, updated_md_file)
                print(f"    -> Copied to: {updated_md_file.name}")
            except Exception as e:
                print(f"    [X] Failed to copy file: {e}")
                failed_count += 1
                continue
            
            # Replace section in the copied markdown file
            if replace_pricing_section_in_md(updated_md_file, pricing_content, club_name):
                print(f"    [OK] Successfully updated")
                success_count += 1
            else:
                print(f"    [X] Failed to update (section not found)")
                failed_count += 1
    
    # Summary
    print("\n" + "=" * 60)
    print(f"SUMMARY:")
    print(f"  Output directory: {updated_dir}")
    print(f"  Text files processed: {len(mapping)}")
    print(f"  Total MD files updated: {total_files_processed}")
    print(f"  Successful: {success_count}")
    print(f"  Failed: {failed_count}")
    print("=" * 60)


if __name__ == "__main__":
    main()