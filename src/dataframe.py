"""
src/dataframe.py — typed single-row DataFrame wrapper.
"""
import pandas as pd


class AsyncStructuredDataFrame:
    """Single-row pandas DataFrame with strict dtype enforcement."""

    def __init__(self, columns_dtype: dict[str, str]) -> None:
        self.columns_dtype = columns_dtype
        self.df = pd.DataFrame(
            {col: pd.Series([self._default(dt)], dtype=dt)
             for col, dt in columns_dtype.items()}
        )

    @staticmethod
    def _default(dtype: str):
        if dtype == "bool":
            return False
        if "int" in dtype or "float" in dtype:
            return 0
        return None

    async def load_from_dict(self, record: dict) -> None:
        for col in self.df.columns:
            val = record.get(col)
            if isinstance(val, list) and len(val) == 1:
                val = val[0]
            dtype_name = self.df[col].dtype.name
            if val is None:
                val = self._default(dtype_name)
            else:
                try:
                    val = self.df[col].dtype.type(val)
                except Exception:
                    val = self._default(dtype_name)
            self.df.iloc[0, self.df.columns.get_loc(col)] = val

    async def clear(self) -> None:
        for col in self.df.columns:
            self.df.iloc[0, self.df.columns.get_loc(col)] = self._default(
                self.df[col].dtype.name
            )