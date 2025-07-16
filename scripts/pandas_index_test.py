from typing import Any, cast
import pandas as pd
import numpy as np
from enum import IntEnum
from datetime import datetime, date
import warnings
from decimal import Decimal

class SubjectType(IntEnum):
    """
    Enum for subject types.
    """
    NONE = 0
    MATH = 1
    CHINESE = 2
    ENGLISH = 3
    PHYSICS = 4
    CHEMISTRY = 5
    BIOLOGY = 6
    HISTORY = 7
    GEOGRAPHY = 8
    POLITICS = 9

class StatisticsType(IntEnum):
    """
    Enum for statistics types.
    """
    SCORE=0
    CLASS_RANK=1
    

def test_mixed_type_multiindex():
    print("=====Testing Mixed Type MultiIndex=====")
    df1 = pd.DataFrame()
    df1[("name", None)] = ["Alice", "Bob", "Charlie"]
    df1[(SubjectType.MATH, StatisticsType.SCORE)] = [95, 85, 75]
    
    df1.columns = pd.MultiIndex.from_tuples(df1.columns) # type: ignore
    print("DataFrame with Mixed Type MultiIndex:")
    print(df1)
    
    # Test accessing mixed type MultiIndex
    print("\nAccessing Mixed Type MultiIndex:")
    print("Name column:\n", df1[("name", None)])
    print("Math Score column:\n", df1[(SubjectType.MATH, StatisticsType.SCORE)])
    
    # Test accessing using row
    for index, row in df1.iterrows():
        print(f"\nRow {index}:")
        print("Name:", row[("name", None)])
        print("Math Score:", row[(SubjectType.MATH, StatisticsType.SCORE)])
        # Assigning value to strictly typed variable
        math_score: Decimal = cast(Decimal, row[(SubjectType.MATH, StatisticsType.SCORE)])
        print("Math Score (typed):", math_score)
    
    print("=====Testting Mixing Flat and MultiIndex=====")
    df2 = pd.DataFrame()
    df2["name"] = ["Alice", "Bob", "Charlie"]
    df2[(SubjectType.MATH, StatisticsType.SCORE)] = [95, 85, 75]
    
    # df2.columns = pd.MultiIndex.from_tuples(df2.columns) # type: ignore
    print("DataFrame with Flat and MultiIndex:")
    print(df2)
    

if __name__ == "__main__":
    # Suppress warnings for cleaner output
    warnings.filterwarnings('ignore')
    
    test_mixed_type_multiindex()
