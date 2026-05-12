"""
Data Analysis Tools Module
Contains all data loading, processing, and analysis functions
"""
import pandas as pd
import numpy as np
import sqlite3
import os

# Data Loading Functions 

def load_csv_safe(file_path, encoding_list=['utf-8', 'gbk', 'gb2312', 'latin1']):
    """Safely load a CSV file, automatically trying different encodings"""
    for encoding in encoding_list:
        try:
            df = pd.read_csv(file_path, encoding=encoding)
            return df
        except Exception:
            continue
    return None

def init_database_connection(data_folder):
    """
    Initialize database connection from existing database file
    Returns: (conn, df_perf, df_player, df_agents, df_matches)
    """
    # Connect to existing valorant_data.db database
    db_path = os.path.join(data_folder, 'valorant_data.db')
    
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Database file not found: {db_path}")
    
    # Connect to database with thread-safe settings (managed by Flask)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=10)
    
    # Create maps_stats table if it doesn't exist
    try:
        create_maps_stats_table = """
        CREATE TABLE IF NOT EXISTS maps_stats (
            map_name TEXT PRIMARY KEY,
            times_played INTEGER,
            attack_win_rate REAL,
            defense_win_rate REAL
        )
        """
        conn.execute(create_maps_stats_table)
        
        # Insert default map statistics data if table is empty
        check_empty = "SELECT COUNT(*) FROM maps_stats"
        cursor = conn.cursor()
        cursor.execute(check_empty)
        if cursor.fetchone()[0] == 0:
            insert_maps_data = """
            INSERT INTO maps_stats (map_name, times_played, attack_win_rate, defense_win_rate) VALUES
            ('Lotus', 18, 51, 49),
            ('Abyss', 14, 58, 42),
            ('Corrode', 13, 53, 47),
            ('Ascent', 11, 50, 50),
            ('Bind', 11, 46, 54),
            ('Sunset', 11, 39, 61),
            ('Haven', 10, 58, 42)
            """
            conn.execute(insert_maps_data)
            conn.commit()
            print("[INFO] maps_stats table created and populated with default data")
        else:
            print("[INFO] maps_stats table already exists with data")
    except Exception as e:
        print(f"[ERROR] Failed to create/populate maps_stats table: {e}")
    
    # Load DataFrames from database tables for analysis
    try:
        df_perf = pd.read_sql_query("SELECT * FROM performance_data", conn)
        df_player = pd.read_sql_query("SELECT * FROM player_stats", conn)
        df_agents = pd.read_sql_query("SELECT * FROM agents_stats", conn)
        df_matches = pd.read_sql_query("SELECT * FROM matches_overview", conn)
        
        print(f"[INFO] Database loaded successfully from: {db_path}")
        print(f"[INFO] Tables loaded: performance_data ({len(df_perf)} rows), player_stats ({len(df_player)} rows), agents_stats ({len(df_agents)} rows), matches_overview ({len(df_matches)} rows)")
    except Exception as e:
        print(f"[ERROR] Failed to load tables from database: {e}")
        raise
    
    return conn, df_perf, df_player, df_agents, df_matches


# Match Situation Analysis Functions 

def get_team_matches(conn, team_name):
    """Get all match IDs for a team"""
    try:
        with conn:
            sql = "SELECT match_id FROM matches_overview WHERE LOWER(team_A) = LOWER(?) OR LOWER(team_B) = LOWER(?)"
            cur = conn.cursor()
            cur.execute(sql, [team_name, team_name])
            results = cur.fetchall()
        
        return [row[0] for row in results] if results else None
    except Exception as e:
        print(f"Team query error: {e}")
        return None

def get_team_matches_with_players(conn, team_name):
    """Get all match IDs for a team with player names using table join"""
    try:
        with conn:
            sql = """
            SELECT DISTINCT 
                mo.match_id,
                GROUP_CONCAT(ps.player_name, ', ') as player_names
            FROM matches_overview mo
            LEFT JOIN player_stats ps ON LOWER(ps.team_name) = LOWER(?)
            WHERE LOWER(mo.team_A) = LOWER(?) OR LOWER(mo.team_B) = LOWER(?)
            GROUP BY mo.match_id
            ORDER BY mo.match_id DESC
            """
            cur = conn.cursor()
            cur.execute(sql, [team_name, team_name, team_name])
            results = cur.fetchall()
        
        if results:
            match_ids = [row[0] for row in results]
            # Get player names from the first result (should be same for all matches)
            player_names = results[0][1] if results[0][1] else ""
            return match_ids, player_names
        return None, ""
    except Exception as e:
        print(f"Team query error: {e}")
        return None, ""

def get_match_detail(conn, match_id):
    """Get detailed information for a single match"""
    try:
        with conn:
            sql = "SELECT * FROM matches_overview WHERE match_id = ?"
            cur = conn.cursor()
            cur.execute(sql, [match_id])
            result = cur.fetchone()
            
            if not result:
                return None
            
            headers = [desc[0] for desc in cur.description]
            match_data = dict(zip(headers, result))
            
            # Convert NumPy types to native Python types
            for key, value in match_data.items():
                if hasattr(value, 'item'):  # NumPy types have item() method
                    match_data[key] = value.item()
        
        return match_data
    except Exception as e:
        print(f"Match detail query error: {e}")
        return None

# Agent Utilization Analysis Functions 

def get_overall_level(total_util):
    """Determine the level based on total utilization rate"""
    if total_util >= 70:
        return 'extremely high'
    elif 50 <= total_util < 70:
        return 'high'
    elif 30 <= total_util < 50:
        return 'moderate'
    elif 1 <= total_util < 30:
        return 'low'
    else:
        return 'not appearing'

def get_agent_utilization(conn, agent_name):
    """Get the map utilization rate analysis for an agent"""
    try:
        with conn:
            cur = conn.cursor()
            sql_exist = "SELECT agent_name FROM agents_stats WHERE LOWER(agent_name)=LOWER(?)"
            cur.execute(sql_exist, [agent_name])
            row = cur.fetchone()
            
            if row is None:
                return None
            
            canonical_name = row[0]
            
            # Get total utilization rate
            sql_util = "SELECT total_utilization FROM agents_stats WHERE agent_name = ?"
            cur.execute(sql_util, [canonical_name])
            total_utilization = cur.fetchone()[0]
            
            overall_level = get_overall_level(total_utilization)
            
            if overall_level == 'not appearing':
                return None
            
            # Get Top3 maps
            sql_maps = """
                SELECT 'Lotus' AS map_name, Lotus AS util FROM agents_stats WHERE agent_name = ?
                UNION ALL
                SELECT 'Abyss' AS map_name, Abyss AS util FROM agents_stats WHERE agent_name = ?
                UNION ALL
                SELECT 'Corrode' AS map_name, Corrode AS util FROM agents_stats WHERE agent_name = ?
                UNION ALL
                SELECT 'Ascent' AS map_name, Ascent AS util FROM agents_stats WHERE agent_name = ?
                UNION ALL
                SELECT 'Bind' AS map_name, Bind AS util FROM agents_stats WHERE agent_name = ?
                UNION ALL
                SELECT 'Sunset' AS map_name, Sunset AS util FROM agents_stats WHERE agent_name = ?
                UNION ALL
                SELECT 'Haven' AS map_name, Haven AS util FROM agents_stats WHERE agent_name = ?
                ORDER BY util DESC LIMIT 3
            """
            cur.execute(sql_maps, [canonical_name]*7)
            top3_maps = cur.fetchall()
        
        return {
            'agent_name': canonical_name,
            'total_utilization': float(total_utilization),
            'level': overall_level,
            'top_3_maps': [{'map': m, 'utilization': float(u)} for m, u in top3_maps]
        }
    except Exception as e:
        print(f"Agent analysis error: {e}")
        return None

# Player Performance Analysis Functions 

def get_player_performance(conn, player_name):
    """Get player performance analysis"""
    try:
        # SQL query to get all player statistics
        sql_player = """
        SELECT 
            Player_name,
            SUM(COALESCE("2K", 0)) * 0.2 + 
            SUM(COALESCE("3K", 0)) * 0.4 + 
            SUM(COALESCE("4K", 0)) * 0.6 + 
            SUM(COALESCE("5K", 0)) * 0.8 AS multi_kill_score,
            SUM(COALESCE("1v1", 0)) AS clutch_1v1,
            SUM(COALESCE("1v2", 0)) AS clutch_1v2,
            SUM(COALESCE("1v1", 0)) + SUM(COALESCE("1v2", 0)) AS clutch_total,
            SUM(COALESCE("PL", 0)) AS plant_count,
            SUM(COALESCE("DE", 0)) AS defuse_count,
            SUM(COALESCE("PL", 0)) + SUM(COALESCE("DE", 0)) AS plant_defuse_total,
            SUM(COALESCE("ECON", 0)) AS total_econ,
            SUM(COALESCE("3K", 0)) AS round_3k,
            SUM(COALESCE("4K", 0)) AS round_4k,
            SUM(COALESCE("5K", 0)) AS round_5k
        FROM performance_data 
        WHERE LOWER(Player_name) = LOWER(?)
        GROUP BY Player_name
        """
        
        cur = conn.cursor()
        cur.execute(sql_player, [player_name])
        result = cur.fetchone()
        
        if result is None:
            return None
        
        # Extract data from result tuple
        _, multi_kill_score, clutch_1v1, clutch_1v2, clutch_total, \
        plant_count, defuse_count, plant_defuse_total, total_econ, \
        round_3k, round_4k, round_5k = result
        
        # Generate highlight description
        highlights = []
        if round_5k > 0:
            highlights.append(f"{int(round_5k)}×5K")
        if round_4k > 0:
            highlights.append(f"{int(round_4k)}×4K")
        if round_3k > 0 and round_4k == 0 and round_5k == 0:
            highlights.append("mainly 3K")
        
        return {
            'player_name': player_name,
            'multi_kill_score': float(multi_kill_score) if multi_kill_score else 0.0,
            'clutch_total': int(clutch_total) if clutch_total else 0,
            'clutch_1v1': int(clutch_1v1) if clutch_1v1 else 0,
            'clutch_1v2': int(clutch_1v2) if clutch_1v2 else 0,
            'plant_defuse_total': int(plant_defuse_total) if plant_defuse_total else 0,
            'plant_count': int(plant_count) if plant_count else 0,
            'defuse_count': int(defuse_count) if defuse_count else 0,
            'total_econ': int(total_econ) if total_econ else 0,
            'team_avg_economy': float(total_econ/len(player_name) if len(player_name) > 0 else 1),  # Avoid division by zero     
            'highlights': highlights,
            'stats': {
                'multi_3k': int(round_3k) if round_3k else 0,
                'multi_4k': int(round_4k) if round_4k else 0,
                'multi_5k': int(round_5k) if round_5k else 0
            }
        }
    except Exception as e:
        print(f"Player analysis error: {e}")
        return None

# Map Data Statistics Functions 

def get_map_statistics(conn, map_name):
    """Get map statistics data using SQL query"""
    try:
        # SQL query to get map statistics
        sql_map_stats = """
        SELECT 
            map_name,
            times_played,
            attack_win_rate,
            defense_win_rate
        FROM maps_stats
        WHERE LOWER(map_name) = LOWER(?)
        """
        
        map_df = pd.read_sql_query(sql_map_stats, conn, params=[map_name])
        
        if map_df.empty:
            return None
        
        map_data = map_df.iloc[0]
        
        return {
            'map_name': map_data['map_name'],
            'times_played': int(map_data['times_played']),
            'attack_win_rate': f"{int(map_data['attack_win_rate'])}%",
            'defense_win_rate': f"{int(map_data['defense_win_rate'])}%"
        }
    except Exception as e:
        print(f"Map statistics query error: {e}")
        return None

def generate_map_stats_chart(map_name, attack_win_rate_str, defense_win_rate_str):
    """Generate pie chart for map statistics (Base64 encoded)"""
    try:
        import matplotlib.pyplot as plt
        import base64
        from io import BytesIO
        
        # Extract numeric values (remove %)
        attack_rate = int(attack_win_rate_str.replace('%', ''))
        defense_rate = int(defense_win_rate_str.replace('%', ''))
        
        # Create pie chart
        fig, ax = plt.subplots(figsize=(10, 8))
        
        labels = ['Attack Win Rate', 'Defense Win Rate']
        sizes = [attack_rate, defense_rate]
        colors = ['#FF6B6B', '#4ECDC4']
        explode = (0.05, 0.05)
        
        wedges, texts, autotexts = ax.pie(sizes, labels=labels, colors=colors, 
                                           autopct='%1.1f%%', startangle=90,
                                           explode=explode, textprops={'fontsize': 12})
        
        # Beautify text
        for autotext in autotexts:
            autotext.set_color('white')
            autotext.set_fontweight('bold')
            autotext.set_fontsize(11)
        
        for text in texts:
            text.set_fontsize(12)
            text.set_fontweight('bold')
        
        ax.set_title(f'Win Rate Distribution - {map_name}', fontsize=16, fontweight='bold', pad=20)
        
        # Convert to Base64
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.read()).decode()
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
    
    except Exception as e:
        print(f"Map chart generation error: {e}")
        return None

#  Team Analysis Functions

def get_all_teams(conn):
    """Get all available teams"""
    df = pd.read_sql_query(
        "SELECT DISTINCT team_name FROM player_stats ORDER BY team_name",
        conn
    )
    return df['team_name'].tolist() if not df.empty else []

def get_team_players(conn, team_name):
    """Get all players in a team"""
    df = pd.read_sql_query(
        "SELECT player_name, player_id, rating, acs FROM player_stats WHERE team_name = ? ORDER BY rating DESC",
        conn,
        params=[team_name]
    )
    return df.to_dict('records') if not df.empty else []

def get_team_metrics(conn, team_name):
    """Get team key metrics - uses get_team_averages for average calculations"""
    return get_team_averages(conn, team_name)

def get_team_averages(conn, team_name):
    try:
        df = pd.read_sql_query(
            "SELECT AVG(acs) as avg_acs, AVG(kd_ratio) as avg_kd, AVG(rating) as avg_rating FROM player_stats WHERE team_name = ?",
            conn,
            params=[team_name]
        )
        if not df.empty:
            return {
                'acs': float(df.iloc[0]['avg_acs']) if df.iloc[0]['avg_acs'] else 0,
                'kd_ratio': float(df.iloc[0]['avg_kd']) if df.iloc[0]['avg_kd'] else 0,
                'rating': float(df.iloc[0]['avg_rating']) if df.iloc[0]['avg_rating'] else 0
            }
    except:
        pass
    return {'acs': 0, 'kd_ratio': 0, 'rating': 0}

def find_player_with_sql(conn, identifier):
    """Use SQL to search for a player by name or ID"""
    try:
        if identifier.isdigit():
            # Search by ID
            sql = f"SELECT * FROM player_stats WHERE player_id = {int(identifier)};"
        else:
            # Fuzzy match by name
            sql = f"SELECT * FROM player_stats WHERE player_name LIKE '%{identifier}%' COLLATE NOCASE;"
        
        result = pd.read_sql(sql, conn)
        
        if len(result) == 0:
            return None
        else:
            return result.iloc[0].to_dict()
    except:
        return None

def get_league_averages(conn):
    """Get league averages"""
    try:
        df = pd.read_sql_query(
            "SELECT AVG(acs) as avg_acs, AVG(kd_ratio) as avg_kd FROM player_stats",
            conn
        )
        if not df.empty:
            return {
                'acs': float(df.iloc[0]['avg_acs']) or 0,
                'kd_ratio': float(df.iloc[0]['avg_kd']) or 0
            }
    except:
        pass
    return {'acs': 0, 'kd_ratio': 0}

def generate_player_query_report(conn, player_name, league_avg):
    """Generate player query report using SQL queries"""
    try:
        # Get player data using SQL
        player_df = pd.read_sql_query(
            "SELECT player_name, player_id, team_name, acs, kd_ratio, kast, rounds FROM player_stats WHERE player_name = ?",
            conn,
            params=[player_name]
        )
        
        if player_df.empty:
            return "Player not found!"
        
        player = player_df.iloc[0]
        player_name_val = player.get('player_name', 'Unknown')
        player_id = player.get('player_id', 'N/A')
        team_name = player.get('team_name', 'Unknown')
        acs = float(player.get('acs', 0))
        kd_ratio = float(player.get('kd_ratio', 0))
        kast = player.get('kast', 'N/A')
        rounds = player.get('rounds', 'N/A')
        
        report = f"""
{'='*60}
Player Report: {player_name_val} (ID: {player_id})
Team: {team_name}
{'='*60}

1. Core Metrics (Higher = Better)
   Average Combat Score (ACS): {acs:.1f}
   Kill/Death Ratio (KD): {kd_ratio:.2f}
   KAST Rate: {kast}

2. Strength Evaluation
"""    
        # Personal ability evaluation
        if acs > league_avg['acs'] and kd_ratio > league_avg['kd_ratio']:
            report += "   Shows strong individual ability (ACS and KD are higher than league average).\n"
        else:
            report += "   Individual ability is average or needs improvement (ACS or KD is below league average).\n"
        
        # Team contribution evaluation
        kast_str = str(kast)
        if isinstance(kast_str, str):
            kast_numeric = int(kast_str.replace('%', '')) if '%' in kast_str else 0
        else:
            kast_numeric = int(kast_str) if kast_str else 0
        
        if kast_numeric > 0:
            report += "   Makes significant team contributions (KAST indicates good team play).\n"
        else:
            report += "   Team contribution information not available.\n"
        
        report += f"""
3. Match Participation
   Total rounds participated: {rounds}

{'='*60}"""
        
        return report
    except Exception as e:
        return f"Error generating player report: {str(e)}"

def generate_team_analysis_report(conn, team_name):
    """Generate team comprehensive analysis report with player names"""
    try:
        # Get all team player data
        df = pd.read_sql_query(
            "SELECT player_name, rating, acs, kd_ratio, kast FROM player_stats WHERE team_name = ? ORDER BY rating DESC",
            conn,
            params=[team_name]
        )
        
        if df.empty:
            return f"Team '{team_name}' not found or has no players."
        
        # Get team averages using SQL AVG() function
        avg_df = pd.read_sql_query(
            "SELECT COUNT(*) as player_count, AVG(acs) as avg_acs, AVG(kd_ratio) as avg_kd FROM player_stats WHERE team_name = ?",
            conn,
            params=[team_name]
        )
        
        player_count = int(avg_df.iloc[0]['player_count']) if not avg_df.empty else 0
        avg_acs = float(avg_df.iloc[0]['avg_acs']) if not avg_df.empty and avg_df.iloc[0]['avg_acs'] else 0
        avg_kd = float(avg_df.iloc[0]['avg_kd']) if not avg_df.empty and avg_df.iloc[0]['avg_kd'] else 0
        
        # Get player names list
        player_names = df['player_name'].tolist()
        players_str = ", ".join(player_names)
        
        report = f"""
{'='*60}
Team Analysis Report: {team_name}
{'='*60}

Team Members ({player_count} players):
{players_str}

Detailed Player Statistics:
"""
        
        for idx, (_, player) in enumerate(df.iterrows(), 1):
            report += f"   {idx}. {player['player_name']}\n"
            report += f"      Rating: {player['rating']}, ACS: {player['acs']:.1f}, KD: {player['kd_ratio']:.2f}, KAST: {player['kast']}\n"
        
        report += f"""
Team Metrics:
   Average ACS: {avg_acs:.1f}
   Average KD: {avg_kd:.2f}
   Player Count: {player_count}

{'='*60}"""
        
        return report
    except Exception as e:
        return f"Error analyzing team: {str(e)}"

# Report Generation Functions 

def generate_agent_report_html(agent_name, total_utilization, level, top_3_maps):
    """Generate detailed agent analysis report in plain text format"""
    maps_str = ", ".join([f"{m['map']} ({m['utilization']}%)" for m in top_3_maps])
    
    report = f"""{agent_name} | Utilization: {total_utilization}% | Level: {level.upper()} | Top Maps: {maps_str}

If you are playing on these maps, selecting {agent_name} might improve your win rate."""
    return report

def generate_player_report_html(player_name, stats):
    """Generate detailed player performance report in plain text format"""
    # Safely get values from stats dict
    multi_3k = stats['stats'].get('multi_3k', 0) if 'stats' in stats else 0
    multi_4k = stats['stats'].get('multi_4k', 0) if 'stats' in stats else 0
    multi_5k = stats['stats'].get('multi_5k', 0) if 'stats' in stats else 0
    plant_count = stats.get('plant_count', 0)
    defuse_count = stats.get('defuse_count', 0)
    plant_defuse_total = stats.get('plant_defuse_total', 0)
    total_econ = stats.get('total_econ', 0)
    team_avg_economy = stats.get('team_avg_economy', 1)  # Default is 1 to avoid division by zero
    
    report = f"""{player_name} - Player Performance Analysis

1. Multi-kill Ability
   Composite Score: {stats.get('multi_kill_score', 0):.2f}
   Formula: 2K×20% + 3K×40% + 4K×60% + 5K×80%

2. Clutch Ability (1v1/1v2)
   1v1 Victories: {stats.get('clutch_1v1', 0)} | 1v2 Victories: {stats.get('clutch_1v2', 0)} | Total: {stats.get('clutch_total', 0)}
   {'✓ Excellent 1v1 performance' if stats.get('clutch_total', 0) > 0 else '⚠ Limited 1v1 experience'}

3. Highlights (3K/4K/5K)
   3K: {multi_3k} | 4K: {multi_4k} | 5K: {multi_5k}

4. Objective Handling (Plant/Defuse)
   Plants: {plant_count} | Defuses: {defuse_count} | Total: {plant_defuse_total}
   {'✓ Active in objective plays' if plant_defuse_total > 5 else '⚠ Limited participation in objectives'}

5. Economy Management
   Personal Total: ${total_econ} | Team Average: ${team_avg_economy}
   {'✓ Good economy management' if total_econ >= team_avg_economy  else '⚠ Needs improvement'}"""
    return report

def generate_team_chart(conn, team_name):
    """Generate a team analysis comparison chart (player comparison)"""
    try:
        import matplotlib.pyplot as plt
        import base64
        from io import BytesIO
        
        # Get all player data for the team
        df = pd.read_sql_query(
            "SELECT player_name, acs, kd_ratio FROM player_stats WHERE team_name = ? ORDER BY acs DESC LIMIT 5",
            conn,
            params=[team_name]
        )
        
        if df.empty:
            return None
        
        # Create comparison charts
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
        fig.suptitle(f'{team_name} - Team Player Comparison', fontsize=16, fontweight='bold')
        
        # ACS Comparison
        ax1.barh(df['player_name'], df['acs'], color='#1f77b4', edgecolor='black')
        ax1.set_xlabel('Average Combat Score (ACS)', fontsize=12, fontweight='bold')
        ax1.set_title('ACS Comparison', fontsize=12, fontweight='bold')
        ax1.grid(axis='x', alpha=0.3)
        
        # K/D Ratio Comparison
        ax2.barh(df['player_name'], df['kd_ratio'], color='#ff7f0e', edgecolor='black')
        ax2.set_xlabel('Kill/Death Ratio (K/D)', fontsize=12, fontweight='bold')
        ax2.set_title('K/D Ratio Comparison', fontsize=12, fontweight='bold')
        ax2.grid(axis='x', alpha=0.3)
        
        plt.tight_layout()
        
        # Convert to Base64
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.read()).decode()
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
    except Exception as e:
        print(f"Error generating team chart: {e}")
        return None

def generate_player_query_chart(conn, player_name):
    """Generate a radar chart for player query visualization"""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
        import base64
        from io import BytesIO
        
        # Get player data
        player_df = pd.read_sql_query(
            "SELECT * FROM player_stats WHERE player_name = ?",
            conn,
            params=[player_name]
        )
        
        if player_df.empty:
            return None
        
        player = player_df.iloc[0]
        
        # Extract metrics
        acs = float(player.get('acs', 0))
        kd = float(player.get('kd_ratio', 0))
        kast_str = str(player.get('kast', '0%'))
        kast = float(kast_str.replace('%', '')) if '%' in kast_str else 0
        rounds = int(player.get('rounds', 0))
        rating = float(player.get('rating', 0))
        
        # Get league averages using SQL AVG() function
        avg_df = pd.read_sql_query(
            "SELECT AVG(acs) as avg_acs, AVG(kd_ratio) as avg_kd, AVG(rating) as avg_rating FROM player_stats",
            conn
        )
        
        avg_acs = float(avg_df.iloc[0]['avg_acs']) if not avg_df.empty else 250
        avg_kd = float(avg_df.iloc[0]['avg_kd']) if not avg_df.empty else 2.0
        avg_rating = float(avg_df.iloc[0]['avg_rating']) if not avg_df.empty else 2.0
        
        # Normalize metrics to 0-100 range using league averages
        metrics = {
            'ACS': min((acs / avg_acs) * 100, 100) if avg_acs > 0 else 0,
            'K/D Ratio': min((kd / avg_kd) * 100, 100) if avg_kd > 0 else 0,
            'KAST %': kast,
            'Rating': min((rating / avg_rating) * 100, 100) if avg_rating > 0 else 0,
        }
        
        # Create radar chart
        categories = list(metrics.keys())
        values = list(metrics.values())
        values += values[:1]
        
        angles = np.linspace(0, 2 * np.pi, len(categories), endpoint=False).tolist()
        angles += angles[:1]
        
        fig, ax = plt.subplots(figsize=(10, 8), subplot_kw=dict(projection='polar'))
        ax.plot(angles, values, 'o-', linewidth=2, color='#41b883', label=player_name)
        ax.fill(angles, values, alpha=0.25, color='#41b883')
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(categories, fontsize=10, fontweight='bold')
        ax.set_ylim(0, 100)
        ax.set_yticks([20, 40, 60, 80, 100])
        ax.set_title(f'{player_name} - Performance Radar', fontsize=14, fontweight='bold', pad=20)
        ax.grid(True)
        ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))
        
        plt.tight_layout()
        
        
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.read()).decode()
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
    except Exception as e:
        print(f"Error generating player chart: {e}")
        return None

def generate_agent_chart(agent_name, conn):
    """Generate a bar chart for agent map utilization rate"""
    try:
        import matplotlib.pyplot as plt
        import base64
        from io import BytesIO
        
        cur = conn.cursor()
        sql_agent = """
          SELECT Lotus, Abyss, Corrode, Ascent, Bind, Sunset, Haven
          FROM agents_stats WHERE agent_name = ?
        """
        cur.execute(sql_agent, [agent_name])
        util_result = cur.fetchone()
        
        if util_result is None:
            return None
        
        map_columns = ['Lotus', 'Abyss', 'Corrode', 'Ascent', 'Bind', 'Sunset', 'Haven']
        util_rates = list(util_result)
        
        plt.figure(figsize=(12, 6))
        bars = plt.bar(
            x=map_columns,
            height=util_rates,
            color='#1f77b4',
            edgecolor='black',
            linewidth=1
        )
        for bar in bars:
            h = bar.get_height()
            plt.text(bar.get_x() + bar.get_width()/2, h + 1, f'{h}%', ha='center', va='bottom', fontsize=10, fontweight='bold')
        
        plt.title(f'{agent_name} Utilization Rate by Map', fontsize=14, fontweight='bold', pad=20)
        plt.xlabel('Map Name', fontsize=12, fontweight='bold', labelpad=10)
        plt.ylabel('Utilization Rate (%)', fontsize=12, fontweight='bold', labelpad=10)
        plt.ylim(0, 110)
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.tight_layout()
        
        # Convert to base64
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.read()).decode()
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
    except Exception as e:
        print(f"Chart generation error: {e}")
        return None

def generate_match_report_html(conn, match_id):
    """Generate the match report HTML (match overview removed)"""
    # Match overview functionality removed - only performance data analysis is retained
    return ""

def generate_player_chart(player_name, conn):
    """Generate player performance analysis radar chart and multiple analysis charts"""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
        import base64
        from io import BytesIO
        
        # SQL query to get player multi-kill statistics by agent
        sql_multi_by_agent = """
        SELECT 
            Agent_name,
            SUM(COALESCE("2K", 0)) * 0.2 + 
            SUM(COALESCE("3K", 0)) * 0.4 + 
            SUM(COALESCE("4K", 0)) * 0.6 + 
            SUM(COALESCE("5K", 0)) * 0.8 AS multi_score
        FROM performance_data
        WHERE LOWER(Player_name) = LOWER(?)
        GROUP BY Agent_name
        ORDER BY multi_score DESC
        """
        
        # SQL query to get aggregate statistics
        sql_stats = """
        SELECT 
            SUM(COALESCE("2K", 0)) * 0.2 + 
            SUM(COALESCE("3K", 0)) * 0.4 + 
            SUM(COALESCE("4K", 0)) * 0.6 + 
            SUM(COALESCE("5K", 0)) * 0.8 AS multi_score,
            SUM(COALESCE("1v1", 0)) + SUM(COALESCE("1v2", 0)) AS total_clutch,
            SUM(COALESCE("1v1", 0)) AS clutch_1v1,
            SUM(COALESCE("1v2", 0)) AS clutch_1v2,
            SUM(COALESCE("PL", 0)) + SUM(COALESCE("DE", 0)) AS total_objectives,
            SUM(COALESCE("PL", 0)) AS plant_count,
            SUM(COALESCE("DE", 0)) AS defuse_count,
            SUM(COALESCE("ECON", 0)) AS total_econ,
            SUM(COALESCE("3K", 0)) AS round_3k,
            SUM(COALESCE("4K", 0)) AS round_4k,
            SUM(COALESCE("5K", 0)) AS round_5k
        FROM performance_data
        WHERE LOWER(Player_name) = LOWER(?)
        """
        
        agent_scores = pd.read_sql(sql_multi_by_agent, conn, params=[player_name])
        stats_df = pd.read_sql(sql_stats, conn, params=[player_name])
        
        if stats_df.empty:
            return None
        
        # Extract stats from query result
        stats_row = stats_df.iloc[0]
        multi_score = stats_row['multi_score'] or 0
        clutch_1v1 = stats_row['clutch_1v1'] or 0
        clutch_1v2 = stats_row['clutch_1v2'] or 0
        clutch_total = stats_row['total_clutch'] or 0
        plant_count = stats_row['plant_count'] or 0
        defuse_count = stats_row['defuse_count'] or 0
        plant_defuse_total = stats_row['total_objectives'] or 0
        total_econ = stats_row['total_econ'] or 0
        team_avg_economy = stats_row['total_econ/len(player_name) if len(player_name) > 0 else 1']  # Avoid division by zero 
        
        # Create metrics for radar chart
        metrics = {
            'Multi-kill\nAbility': min(multi_score * 5, 100),
            'Clutch\nAbility': min(clutch_total * 10, 100),
            'Objective\nAbility': min(plant_defuse_total * 8, 100),
            'Economy\nManagement': min((total_econ / max(1, team_avg_economy)) * 100, 100)
        }
        
        # Create figure/subplots
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle(f'{player_name} Performance Analysis Report', fontsize=16, fontweight='bold', y=0.98)
        
        # Radar chart
        categories = list(metrics.keys())
        N = len(categories)
        values = list(metrics.values())
        angles = [n / float(N) * 2 * np.pi for n in range(N)]
        values += values[:1]
        angles += angles[:1]
        
        ax1.plot(angles, values, 'o-', linewidth=2, color='#FF6B6B', markersize=6)
        ax1.fill(angles, values, alpha=0.25, color='#FF6B6B')
        ax1.set_xticks(angles[:-1])
        ax1.set_xticklabels(categories[:-1], fontsize=9)
        ax1.set_ylim(0, 100)
        ax1.set_title('Multi-dimensional Ability', fontsize=12, fontweight='bold', pad=10)
        ax1.grid(True, alpha=0.3)
        
        # Multi-kill by agent
        if not agent_scores.empty:
            agent_scores_sorted = agent_scores.sort_values('multi_score', ascending=True)
            ax2.barh(range(len(agent_scores_sorted)), agent_scores_sorted['multi_score'], color='#41b883')
            ax2.set_yticks(range(len(agent_scores_sorted)))
            ax2.set_yticklabels(agent_scores_sorted['Agent_name'].tolist(), fontsize=9)
            ax2.set_xlabel('Multi-kill Score', fontsize=10)
            ax2.set_title('Multi-kill Score by Agent', fontsize=12, fontweight='bold', pad=10)
            ax2.grid(True, alpha=0.3, axis='x')
        else:
            ax2.text(0.5, 0.5, 'No Agent Data', ha='center', va='center')
            ax2.axis('off')
        
        # Clutch win distribution
        clutch_data = {'1v1': clutch_1v1, '1v2': clutch_1v2}
        clutch_data = {k: v for k, v in clutch_data.items() if v > 0}
        
        if clutch_data:
            wedges, texts, autotexts = ax3.pie(clutch_data.values(), labels=clutch_data.keys(), autopct='%1.1f%%', startangle=90, colors=['#FF9F43', '#10AC84'])
            for autotext in autotexts:
                autotext.set_color('white')
                autotext.set_fontweight('bold')
                autotext.set_fontsize(9)
            ax3.set_title('Clutch Win Distribution', fontsize=12, fontweight='bold', pad=10)
        else:
            ax3.text(0.5, 0.5, 'No Clutch Data', ha='center', va='center')
            ax3.axis('off')
        
        # Key metrics summary
        ax4.axis('off')
        metrics_text = f"""
Key Metrics:
    
3K: {int(stats_row['round_3k']) if stats_row['round_3k'] else 0}
4K: {int(stats_row['round_4k']) if stats_row['round_4k'] else 0}
5K: {int(stats_row['round_5k']) if stats_row['round_5k'] else 0}

Plants: {int(plant_count)}
Defuses: {int(defuse_count)}

Economy: ${int(total_econ)}
        """
        ax4.text(0.1, 0.5, metrics_text, fontsize=11, family='monospace', verticalalignment='center')
        
        plt.tight_layout()
        
        # Convert to base64
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.read()).decode()
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
    except Exception as e:
        print(f"Player chart generation error: {e}")
        return None

# Match Details Analysis Function 

def get_match_details_analysis(conn, match_id):
    """Get match details analysis data"""
    try:
        # SQL query to get performance data aggregated by team
        sql_match_analysis = """
        SELECT 
            p.Team_name,
            COUNT(DISTINCT p.Player_name) AS player_count,
            SUM(COALESCE(p."2K", 0)) + SUM(COALESCE(p."3K", 0)) + 
            SUM(COALESCE(p."4K", 0)) + SUM(COALESCE(p."5K", 0)) AS total_multi,
            SUM(COALESCE(p."1v1", 0)) + SUM(COALESCE(p."1v2", 0)) AS total_clutch,
            SUM(COALESCE(p."PL", 0)) + SUM(COALESCE(p."DE", 0)) AS total_objectives
        FROM performance_data p
        WHERE p.Match_ID = ?
        GROUP BY p.Team_name
        """
        
        perf_data = pd.read_sql(sql_match_analysis, conn, params=[match_id])
        
        if perf_data.empty:
            return None
        
        # Get player-agent mapping
        sql_players = """
        SELECT DISTINCT 
            Team_name,
            Player_name,
            Agent_name
        FROM performance_data
        WHERE Match_ID = ?
        """
        
        players_df = pd.read_sql(sql_players, conn, params=[match_id])
        
        # Prepare team data
        teams = perf_data['Team_name'].tolist()
        team_a = teams[0] if len(teams) > 0 else 'Team A'
        team_b = teams[1] if len(teams) > 1 else 'Team B'
        
        # Collect players and agents for each team
        def collect_players_agents(team):
            team_players = players_df[players_df['Team_name'] == team]
            result = []
            for _, row in team_players.iterrows():
                result.append({'player': row['Player_name'], 'agent': row['Agent_name']})
            return result
        
        team_a_players = collect_players_agents(team_a)
        team_b_players = collect_players_agents(team_b)
        
        # Extract stats from perf_data
        team_a_stats = perf_data[perf_data['Team_name'] == team_a].iloc[0] if any(perf_data['Team_name'] == team_a) else None
        team_b_stats = perf_data[perf_data['Team_name'] == team_b].iloc[0] if any(perf_data['Team_name'] == team_b) else None
        
        team_a_multi = int(team_a_stats['total_multi']) if team_a_stats is not None and team_a_stats['total_multi'] else 0
        team_b_multi = int(team_b_stats['total_multi']) if team_b_stats is not None and team_b_stats['total_multi'] else 0
        team_a_clutch = int(team_a_stats['total_clutch']) if team_a_stats is not None and team_a_stats['total_clutch'] else 0
        team_b_clutch = int(team_b_stats['total_clutch']) if team_b_stats is not None and team_b_stats['total_clutch'] else 0
        team_a_objectives = int(team_a_stats['total_objectives']) if team_a_stats is not None and team_a_stats['total_objectives'] else 0
        team_b_objectives = int(team_b_stats['total_objectives']) if team_b_stats is not None and team_b_stats['total_objectives'] else 0
        
        return {
            'match_id': int(match_id),
            'match_title': f'Match {match_id}',
            'team_a': team_a,
            'team_b': team_b,
            'team_a_players': team_a_players,
            'team_b_players': team_b_players,
            'team_a_clutch': team_a_clutch,
            'team_b_clutch': team_b_clutch,
            'team_a_multi': team_a_multi,
            'team_b_multi': team_b_multi,
            'team_a_objectives': team_a_objectives,
            'team_b_objectives': team_b_objectives
        }
    except Exception as e:
        print(f"Match details analysis error: {e}")
        return None

def generate_match_details_report_html(match_analysis):
    """Generate match details analysis HTML report"""
    if not match_analysis:
        return None
    
    # Format player lists
    def fmt(players_list):
        return ', '.join([f"{p['player']}({p['agent']})" for p in players_list]) if players_list else 'No data'
    
    team_a_players_str = fmt(match_analysis['team_a_players'])
    team_b_players_str = fmt(match_analysis['team_b_players'])
    
    # Build report with explicit newlines
    report = f"✅ [Match {match_analysis['match_id']} Details Analysis] {match_analysis['match_title']}\n"
    report += f"\nTeam A: {match_analysis['team_a']}\n"
    report += f"Players and Agents: {team_a_players_str}\n"
    report += f"\nTeam B: {match_analysis['team_b']}\n"
    report += f"Players and Agents: {team_b_players_str}\n"
    
    report += f"\n[Key Moment Comparison]\n"
    report += f"Team A clutch wins: {match_analysis['team_a_clutch']} | Team B clutch wins: {match_analysis['team_b_clutch']}\n"
    report += f"{'✓ Team A is stronger in key moments' if match_analysis['team_a_clutch'] > match_analysis['team_b_clutch'] else '✓ Team B is stronger in key moments' if match_analysis['team_b_clutch'] > match_analysis['team_a_clutch'] else 'Both teams are similar in clutch ability'}\n"
    
    report += f"\n[Multi-kill Ability Comparison]\n"
    report += f"Team A multi-kills: {match_analysis['team_a_multi']} | Team B multi-kills: {match_analysis['team_b_multi']}\n"
    report += f"{'✓ Team A excels in multi-kills' if match_analysis['team_a_multi'] > match_analysis['team_b_multi'] else '✓ Team B excels in multi-kills' if match_analysis['team_b_multi'] > match_analysis['team_a_multi'] else 'Multi-kill ability is close on both teams'}\n"
    
    report += f"\n[Objective Completion Comparison]\n"
    report += f"Team A objectives: {match_analysis['team_a_objectives']} | Team B objectives: {match_analysis['team_b_objectives']}\n"
    report += f"{'✓ Team A is more active in executing objectives' if match_analysis['team_a_objectives'] > match_analysis['team_b_objectives'] else '✓ Team B is more active in executing objectives' if match_analysis['team_b_objectives'] > match_analysis['team_a_objectives'] else 'Objective execution is similar on both teams'}\n"
    
    report += f"\n============================================================"
    
    return report

def generate_match_details_chart(match_analysis, conn=None):
    """Generate 2x2 match detail analysis chart (Base64 encoded)"""
    if not match_analysis:
        return None
    
    try:
        import matplotlib.pyplot as plt
        import base64
        from io import BytesIO
        import numpy as np

        # Set font (default sans-serif)
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']
        plt.rcParams['axes.unicode_minus'] = False
        
        # Create 2x2 subplots
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(16, 12))
        fig.suptitle(f"Match {match_analysis.get('match_id', 'N/A')} | {match_analysis.get('match_title', 'Match Analysis')} | {match_analysis.get('date', 'N/A')}", 
                     fontsize=18, fontweight='bold', y=0.98)
        
        team_a = match_analysis['team_a']
        team_b = match_analysis['team_b']
        
        # 1. Multi-kill total bar chart
        bars1 = ax1.bar([team_a, team_b], 
                        [match_analysis['team_a_multi'], match_analysis['team_b_multi']], 
                        color=['#FF6B6B', '#4ECDC4'], alpha=0.8, width=0.6)
        ax1.set_ylabel('Total Multi-kills', fontsize=12)
        ax1.set_title('Team Multi-kills', fontsize=14, fontweight='bold')
        for bar in bars1:
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2, height + 0.3, f'{int(height)}', 
                    ha='center', va='bottom', fontsize=11, fontweight='bold')
        ax1.grid(True, alpha=0.3, axis='y')
        ax1.set_ylim(bottom=0)
        
        # 2. Multi-kill type distribution (using SQL)
        if conn:
            try:
                sql_multi_dist = """
                SELECT 
                    Team_name,
                    SUM(COALESCE("2K", 0)) AS k2,
                    SUM(COALESCE("3K", 0)) AS k3,
                    SUM(COALESCE("4K", 0)) AS k4,
                    SUM(COALESCE("5K", 0)) AS k5
                FROM performance_data
                WHERE Match_ID = ?
                GROUP BY Team_name
                """
                multi_df = pd.read_sql(sql_multi_dist, conn, params=[match_analysis['match_id']])
                
                if not multi_df.empty:
                    multi_cols = ['k2', 'k3', 'k4', 'k5']
                    team_a_row = multi_df[multi_df['Team_name'] == team_a]
                    team_b_row = multi_df[multi_df['Team_name'] == team_b]
                    
                    if not team_a_row.empty and not team_b_row.empty:
                        team_a_kill_dist = [int(team_a_row[col].values[0]) if team_a_row[col].values[0] else 0 for col in multi_cols]
                        team_b_kill_dist = [int(team_b_row[col].values[0]) if team_b_row[col].values[0] else 0 for col in multi_cols]
                        
                        width = 0.35
                        x = np.arange(len(multi_cols))
                        bars2a = ax2.bar(x - width/2, team_a_kill_dist, width, label=team_a, 
                                        color='#FF6B6B', alpha=0.8)
                        bars2b = ax2.bar(x + width/2, team_b_kill_dist, width, label=team_b, 
                                        color='#4ECDC4', alpha=0.8)
                        
                        ax2.set_ylabel('Count', fontsize=12)
                        ax2.set_title('Multi-kill Type Distribution', fontsize=14, fontweight='bold')
                        ax2.set_xticks(x)
                        ax2.set_xticklabels(['2K', '3K', '4K', '5K'], fontsize=11)
                        ax2.legend(fontsize=11)
                        ax2.grid(True, alpha=0.3, axis='y')
                        ax2.set_ylim(bottom=0)
                        
                        # Add value labels
                        for bars in [bars2a, bars2b]:
                            for bar in bars:
                                height = bar.get_height()
                                if height > 0:
                                    ax2.text(bar.get_x() + bar.get_width()/2, height, f'{int(height)}',
                                            ha='center', va='bottom', fontsize=10)
                    else:
                        ax2.text(0.5, 0.5, 'No multi-kill data', ha='center', va='center', 
                                transform=ax2.transAxes, fontsize=12)
                        ax2.set_title('Multi-kill Type Distribution', fontsize=14, fontweight='bold')
                else:
                    ax2.text(0.5, 0.5, 'No performance data', ha='center', va='center', 
                            transform=ax2.transAxes, fontsize=12)
                    ax2.set_title('Multi-kill Type Distribution', fontsize=14, fontweight='bold')
            except Exception as e:
                ax2.text(0.5, 0.5, f'Data error: {str(e)[:30]}', ha='center', va='center', 
                        transform=ax2.transAxes, fontsize=10)
                ax2.set_title('Multi-kill Type Distribution', fontsize=14, fontweight='bold')
        else:
            ax2.text(0.5, 0.5, 'No data connection', ha='center', va='center', 
                    transform=ax2.transAxes, fontsize=12)
            ax2.set_title('Multi-kill Type Distribution', fontsize=14, fontweight='bold')
        
        # 3. Clutch bar chart
        bars3 = ax3.bar([team_a, team_b], 
                        [match_analysis['team_a_clutch'], match_analysis['team_b_clutch']], 
                        color=['#FF6B6B', '#4ECDC4'], alpha=0.8, width=0.6)
        ax3.set_ylabel('Clutch Wins', fontsize=12)
        ax3.set_title('Total Clutch Wins', fontsize=14, fontweight='bold')
        for bar in bars3:
            height = bar.get_height()
            ax3.text(bar.get_x() + bar.get_width()/2, height + 0.1, f'{int(height)}', 
                    ha='center', va='bottom', fontsize=11, fontweight='bold')
        ax3.grid(True, alpha=0.3, axis='y')
        ax3.set_ylim(bottom=0)
        
        # 4. Objective bar chart (Plant + Defuse)
        bars4 = ax4.bar([team_a, team_b], 
                        [match_analysis['team_a_objectives'], match_analysis['team_b_objectives']], 
                        color=['#FF6B6B', '#4ECDC4'], alpha=0.8, width=0.6)
        ax4.set_ylabel('Total Objectives', fontsize=12)
        ax4.set_title('Team Objectives (Plant+Defuse)', fontsize=14, fontweight='bold')
        for bar in bars4:
            height = bar.get_height()
            ax4.text(bar.get_x() + bar.get_width()/2, height + 0.1, f'{int(height)}', 
                    ha='center', va='bottom', fontsize=11, fontweight='bold')
        ax4.grid(True, alpha=0.3, axis='y')
        ax4.set_ylim(bottom=0)
        
        # Adjust layout
        plt.tight_layout()
        plt.subplots_adjust(top=0.93)
        
        # Convert to Base64
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.read()).decode()
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
    
    except Exception as e:
        print(f"Chart generation error: {e}")
        return None

