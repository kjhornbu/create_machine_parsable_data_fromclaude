#!/usr/bin/env python3

'''
A script that takes md files from claude and converts the to/from tracts into csv documents parsable by computer

Example Utilization python md_to_csv.py  /Users/kjh60/Dropbox/AgingBXD_DTI/08_DMBA_Claude_Connectome_Validation_Set_RW /Users/kjh60/Desktop/test_claude 1

Where /Users/kjh60/Dropbox/AgingBXD_DTI/08_DMBA_Claude_Connectome_Validation_Set_RW is the path where the Claude data files exist within
and /Users/kjh60/Desktop/test_claude is the path to where the output file will be storage
    with option 1/0 -- 1 indicates the final file should be a single output (this will automatically be saved as DMBA_ComputerParsable_TractDocument.csv in the output directory),
    or 0 to indicate the final file should actually be a file for each region of the brain using a same name formating as the .md input (just saved into the output directory with .csv)

'''
#Preliminaries

import sys, re, copy
import pandas as pd
from pathlib import Path
import posixpath as ppath

# Helper Functions

class csv_doc:
    def __init__(self):
        self.data=[]
        self.header=[]
        self.direction=[]
        self.ROI=[]
        self.count=0
        self.ROI_count=[]
    
    def clear_count(self):
        self.count=0
        
    def increment_count(self):
        self.count=self.count+1
        
    def make_header_row(self,row):
        cleaned_row=self.remove_formatting_from_row(row)
        # find messed up entry and spell out instead
        for ic_e, cleaned_entry in enumerate(cleaned_row):
            foundincorrectname=re.match(r"^DMBA",cleaned_entry)
            foundAbbrevation=re.search(r"(Str\.)",cleaned_entry)
            if foundincorrectname:
                cleaned_row[ic_e]='NODE'
            if foundAbbrevation:
                cleaned_row[ic_e]='STRENGTH IN GROUP'
            
                    
        cleaned_row.extend(['DIRECTION','REGION'])
        self.header.append(cleaned_row)

    def add_data_row(self,row):
        cleaned_row=self.remove_formatting_from_row(row)
        cleaned_row.extend([self.direction,self.ROI])
        self.data.append(cleaned_row)
        
    def remove_formatting_from_row(self,row):
        cleaned_row=[]
        for ir,entry in enumerate(row):
            txt = entry.strip('*')
            cleaned_row.append(txt)
        return cleaned_row
    
    def clear_key_direction(self):
        self.direction=[]
        self.ROI=[]
    
    def key_direction_info(self,info_data,info_num):
        self.ROI_count.append(info_num) # keep track of how many ROI in the dataset added for each.

        # NEW CASE: heading text like "Table 1: Afferents terminating in STD"
        # or "Table 2: Efferents originating from STD" -- no "(ROI -> REGION)"
        # tag and no separate paragraph in between heading and table.
        new_case = re.search(r'(terminating in|originating from)\s+([A-Za-z0-9\-]+)\s*$', info_data)
        if new_case:
            if new_case.group(1) == 'terminating in':
                self.direction = 'TO'
            else:
                self.direction = 'FROM'
            self.ROI = new_case.group(2)
            return

        # OLD CASE: heading/paragraph text carries a "(ROI -> REGION)" or
        # "(REGION -> ROI)" tag, or Source:/Sink: language for white matter.
        result=re.split(r'[:,(,)]',info_data)
        location_ROI=re.search(r"ROI",result[-2]) #re.match is only beginning of strings, this is any part of string
        
        if location_ROI:
            #This is grey matter
            span_ROI=location_ROI.span()
            dir_length=len(result[-2])

            dir_parts=result[-2].split()        
            if span_ROI[1]<(dir_length/2):
                self.direction='TO'
                self.ROI=dir_parts[2]
            else:
                self.direction='FROM'
                self.ROI=dir_parts[0]
        else:
            #go on sinks and sources for WM
            location_source=re.search(r"Source",result[1])
            location_sink=re.search(r"Sink",result[1])
            if location_sink:
                dir_parts=result[1].split()
                self.direction='TO'
                self.ROI=dir_parts[-1]
            elif location_source:
                dir_parts=result[1].split()
                self.direction='FROM'
                self.ROI=dir_parts[-1]
                
    def data_wrangle(self,info_text,data):
        #Does the actual organization and pushing of data into the save_doc
        #info_text is the plain heading string chosen by find_table_title_text()
        for ir,entry_r in enumerate(data):
            if ir == 0 and self.header == []:
                self.key_direction_info(info_text,len(data)-1)
                self.make_header_row(entry_r)
                self.increment_count()
            elif ir == 0:
                if self.count<=1:
                    self.clear_key_direction()
                    self.key_direction_info(info_text,len(data)-1)
                    self.increment_count()

                else:
                    self.increment_count()
                    continue
            elif self.count<=2: 
                self.add_data_row(entry_r)
            
                    
def find_table_title_text(blocks, block_idx):
    """Return the heading text that belongs to the table at block_idx.

    OLD CASE: heading, then a short paragraph, then the table.
    The heading sits two blocks back.

    NEW CASE: heading, then the table right away (no paragraph in between).
    The heading sits one block back.

    Returns None if no heading is found in either position.
    """
    prev2 = blocks[block_idx-2] if block_idx-2 >= 0 else None
    prev1 = blocks[block_idx-1] if block_idx-1 >= 0 else None

    if prev2 is not None and prev2[0] == 'heading':
        # OLD CASE
        return prev2[2]
    elif prev1 is not None and prev1[0] == 'heading':
        # NEW CASE
        return prev1[2]
    else:
        return None


def parse_md(md_text):
    """Yield blocks: ('heading', level, text), ('para', text), ('table', rows)."""
    lines = md_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        # Heading
        m = re.match(r'^(#{1,4})\s+(.*)$', line)
        if m:
            yield ('heading', len(m.group(1)), m.group(2).strip())
            i += 1
            continue
        # Table
        if line.lstrip().startswith('|') and i + 1 < len(lines) and re.match(r'^\s*\|[\s\-:|]+\|\s*$', lines[i+1]):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith('|'):
                if re.match(r'^\s*\|[\s\-:|]+\|\s*$', lines[i]):
                    i += 1
                    continue
                cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                rows.append(cells)
                i += 1
            yield ('table', rows)
            continue
        # Paragraph (collect until blank or block boundary)
        para_lines = []
        while i < len(lines) and lines[i].strip() and not lines[i].lstrip().startswith('|') and not re.match(r'^#{1,4}\s', lines[i]):
            para_lines.append(lines[i])
            i += 1
        if para_lines:
            yield ('para', ' '.join(para_lines).strip())
            
    

def main():
    ## Files to use
    input_directory = sys.argv[1] #Whole directory of md files
    output_directory = sys.argv[2] #directory where combined file should go
    one_out_file = bool(int(sys.argv[3])) #1/0 to save in a combined or single file
    
    files = list(Path(input_directory).glob('*DMBA.md'))
    
    if one_out_file is True:
       
        out_file = ppath.join(output_directory,'DMBA_ComputerParsable_TractDocument.csv')
        ## Actual Thing That does the converting -- As a Single Output File
        save_doc=csv_doc()

        for imf,md_file in enumerate(files):
            print(md_file)
            md_text = Path(md_file).read_text()
            blocks = list(parse_md(md_text)) 
            # This is basically a dataset of Key about phrase, phrase (may be multiple entries here) ..... We are going to iterate over these until we find the table we want ot pull out for the csv
            save_doc.clear_count() #since we aren't creatign new save_docs for each you need to clear the count

            for block_idx, block in enumerate(blocks):
                kind = block[0] # The type of data working with
                print(kind)
                if kind == 'table':
                    info_text=find_table_title_text(blocks,block_idx)
                    data=block[1]
                    print(info_text)
                    print(data)

                    if info_text is None:
                        print(f"WARNING: no heading found near table at block {block_idx} in {md_file}; skipping table")
                        continue

                    save_doc.data_wrangle(info_text,data)

        DataFrame=pd.DataFrame(save_doc.data,columns=save_doc.header[0])
        DataFrame = DataFrame[['REGION','DIRECTION','NODE','STRENGTH IN GROUP']]
        DataFrame['NODE'] = DataFrame['NODE'].str[:3]
        DataFrame.index.name='INDEX'
        DataFrame.to_csv(out_file)
        
        print('Conversion Completed - Saved in Single File')
        
    else:
        ## Actual Thing That does the converting -- As a multi file Process
        for imf,md_file in enumerate(files):
            split_path_to_md=ppath.split(md_file)
            out_file = ppath.join(output_directory,split_path_to_md[1].replace('.md','.csv'))

            md_text = Path(md_file).read_text()
            blocks = list(parse_md(md_text)) 
            # This is basically a dataset of Key about phrase, phrase (may be multiple entries here) ..... We are going to iterate over these until we find the table we want ot pull out for the csv
            save_doc=csv_doc()

            for block_idx, block in enumerate(blocks):
                kind = block[0] # The type of data working with
                if kind == 'table':
                    info_text=find_table_title_text(blocks,block_idx)
                    data=block[1]

                    if info_text is None:
                        print(f"WARNING: no heading found near table at block {block_idx} in {md_file}; skipping table")
                        continue

                    save_doc.data_wrangle(info_text,data)

            DataFrame=pd.DataFrame(save_doc.data,columns=save_doc.header[0])
            DataFrame = DataFrame[['REGION','DIRECTION','NODE','STRENGTH IN GROUP']]
            DataFrame['NODE'] = DataFrame['NODE'].str[:3]
            DataFrame.index.name='INDEX'
            DataFrame.to_csv(out_file)

        print('Conversion Completed - Saved in Multiple Files By Region')
        
if __name__ == '__main__':
    main()
