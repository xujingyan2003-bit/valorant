
import pandas as pd
from datetime import datetime

class MatchesOverviewManager:
    """matches_overview database CRUD manager"""

    def __init__(self, conn, csv_path=None):
        self.conn = conn
        self.csv_path = csv_path
        self.table_name = 'matches_overview'
        self._detect_columns()

    def _detect_columns(self):
        """Auto-detect table columns"""
        try:
            info_df = pd.read_sql(f"PRAGMA table_info({self.table_name})", self.conn)
            self.columns = info_df['name'].tolist()
        except:
            self.columns = []
        
        self.match_id_col = next((c for c in self.columns if c.lower() in ('match_id','matchid')), 'match_id')
        self.team_a_col = next((c for c in self.columns if c.lower() in ('teama','team_a')), 'teamA')
        self.team_b_col = next((c for c in self.columns if c.lower() in ('teamb','team_b')), 'teamB')
        # Try to automatically detect time column
        if 'match_time' in self.columns:
            self.match_time_col = 'match_time'
        elif 'date' in self.columns:
            self.match_time_col = 'date'
        elif 'time' in self.columns:
            self.match_time_col = 'time'
        else:
            self.match_time_col = None

    def list_all(self, limit=None):
        """View all records"""
        limit_sql = f" LIMIT {int(limit)}" if limit else ""
        df = pd.read_sql(f"SELECT * FROM {self.table_name}{limit_sql}", self.conn)
        return df

    def get_by_id(self, match_id):
        """Query by match_id"""
        df = pd.read_sql(f"SELECT * FROM {self.table_name} WHERE {self.match_id_col} = ?", self.conn, params=[match_id])
        if df.empty:
            return None
        return df.iloc[0].to_dict()

    def search_team(self, keyword):
        """Search by team"""
        kw = f"%{keyword}%"
        df = pd.read_sql(
            f"SELECT * FROM {self.table_name} WHERE {self.team_a_col} LIKE ? OR {self.team_b_col} LIKE ?",
            self.conn, params=[kw, kw]
        )
        return df

    def insert(self, **fields):
        """Insert a new match - user must provide all fields"""
        try:
            if self.match_id_col not in fields:
                return {'success': False, 'message': f'{self.match_id_col} is required'}

            match_id = fields[self.match_id_col]
            exists = pd.read_sql(
                f"SELECT 1 FROM {self.table_name} WHERE {self.match_id_col} = ? LIMIT 1",
                self.conn, params=[match_id]
            )
            if not exists.empty:
                return {'success': False, 'message': f'{self.match_id_col}={match_id} already exists'}

            # Filter valid columns
            valid_fields = {k: v for k, v in fields.items() if k in self.columns}

            cols = list(valid_fields.keys())
            vals = list(valid_fields.values())

            placeholders = ','.join(['?' for _ in range(len(cols))])
            sql = f"INSERT INTO {self.table_name} ({', '.join(cols)}) VALUES ({placeholders})"

            cur = self.conn.cursor()
            cur.execute(sql, vals)
            self.conn.commit()
            return {'success': True, 'message': 'Insert successful'}
        except Exception as e:
            return {'success': False, 'message': f'Insert failed: {e}'}

    def update(self, match_id, **fields):
        """Update match info - user provides fields to update"""
        try:
            if not fields:
                return {'success': False, 'message': 'No update fields provided'}

            valid_fields = {k: v for k, v in fields.items() if k in self.columns and k != self.match_id_col}
            if not valid_fields:
                return {'success': False, 'message': 'No valid fields to update'}

            set_clause = ', '.join([f"{k} = ?" for k in valid_fields.keys()])
            sql = f"UPDATE {self.table_name} SET {set_clause} WHERE {self.match_id_col} = ?"
            vals = list(valid_fields.values()) + [match_id]

            cur = self.conn.cursor()
            cur.execute(sql, vals)
            self.conn.commit()

            return {'success': True, 'message': 'Update successful'}
        except Exception as e:
            return {'success': False, 'message': f'Update failed: {e}'}

    def delete(self, match_id):
        """Delete match record"""
        try:
            cur = self.conn.cursor()
            cur.execute(f"DELETE FROM {self.table_name} WHERE {self.match_id_col} = ?", [match_id])
            self.conn.commit()

            if cur.rowcount > 0:
                return {'success': True, 'message': 'Delete successful'}
            else:
                return {'success': False, 'message': 'No such record found'}
        except Exception as e:
            return {'success': False, 'message': f'Delete failed: {e}'}

    def export_to_csv(self, output_path=None):
        """Export to CSV"""
        try:
            df = pd.read_sql(f"SELECT * FROM {self.table_name}", self.conn)
            if output_path is None:
                output_path = f"matches_overview_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
            return {'success': True, 'message': f'Exported to: {output_path}', 'path': output_path}
        except Exception as e:
            return {'success': False, 'message': f'Export failed: {e}'}

    def recent_matches(self, n=5):
        """Query most recent N matches"""
        if not self.match_time_col:
            return pd.DataFrame()
        try:
            sql = f"""
                SELECT * FROM (
                    SELECT * FROM {self.table_name}
                    ORDER BY {self.match_time_col} DESC
                    LIMIT {n}
                ) sub
                ORDER BY {self.match_time_col} DESC
            """
            df = pd.read_sql(sql, self.conn)
            return df
        except Exception as e:
            return pd.DataFrame()

    def get_columns_info(self):
        """Get column info for the table"""
        return {
            'columns': self.columns,
            'match_id_col': self.match_id_col,
            'team_a_col': self.team_a_col,
            'team_b_col': self.team_b_col,
            'match_time_col': self.match_time_col
        }