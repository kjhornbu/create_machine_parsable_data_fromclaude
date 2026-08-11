#Preliminaries

import sys, re, copy
import pandas as pd
from pathlib import Path
import posixpath as ppath


class csv_doc: 
    def __init__(self,path):
        self.path = path

    def open_csv(self):
        df = pd.read_csv(self.path) 
        self.df = df

def main():
            
    main_file = sys.argv[1] #csv_file that is the main file for the project
    file_to_add = sys.argv[2] #csv_file that has updated tract entries that we want to add to the main file to update


    main=csv_doc(main_file)
    to_add=csv_doc(file_to_add)

    main.open_csv()
    to_add.open_csv()

    df = pd.concat([main.df, to_add.df], ignore_index=True)
    df.drop(columns=['INDEX'],inplace=True)
    df.index.name='INDEX'

    df.to_csv(main_file)

if __name__ == '__main__':
    main()
