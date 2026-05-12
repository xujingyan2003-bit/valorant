
from flask import Flask, jsonify, request, render_template, send_file, g
from flask_cors import CORS
import pandas as pd
import sqlite3
import os
import json
from datetime import datetime
import io
import threading

# Import data loading and analysis modules
from analysis_utils import (
    load_csv_safe, 
    init_database_connection,
    get_team_matches,
    get_team_matches_with_players,
    get_match_detail,
    get_agent_utilization,
    get_player_performance,
    get_map_statistics,
    generate_agent_report_html,
    generate_player_report_html,
    generate_agent_chart,
    generate_player_chart,
    generate_match_report_html,
    get_match_details_analysis,
    generate_match_details_report_html,
    generate_match_details_chart,
    generate_map_stats_chart,
    find_player_with_sql,
    get_league_averages,
    generate_player_query_report,
    generate_team_analysis_report,
    generate_team_chart,
    generate_player_query_chart
)

from matches_manager import MatchesOverviewManager

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Global data object and connection
df_perf = None
df_player = None
df_agents = None
df_matches = None
DATA_FOLDER = None
global_db_conn = None # Global in-memory DB connection
thread_local = threading.local()

# Get or create DB connection (thread-safe, use global in-memory DB)
def get_db():
    """Get global in-memory DB connection (thread-safe)"""
    return global_db_conn

# Utility: Convert NumPy types to native Python types
def convert_numpy_to_python(obj):
    """Recursively convert NumPy types to native Python types"""
    if isinstance(obj, dict):
        return {k: convert_numpy_to_python(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [convert_numpy_to_python(item) for item in obj]
    elif hasattr(obj, 'item'): # NumPy types
        return obj.item()
    return obj

# Init app
def init_app():
    global df_perf, df_player, df_agents, df_matches, DATA_FOLDER, global_db_conn
    
    # Set data file path
    DATA_FOLDER = r'Valorant Champions 2025 Paris -player & match data'
    
    # Initialize database connection and load data from database file instead of CSV
    try:
        global_db_conn, df_perf, df_player, df_agents, df_matches = init_database_connection(DATA_FOLDER)
        print("[INFO] Application initialized, database loaded successfully")
    except Exception as e:
        print(f"[ERROR] Failed to initialize application: {e}")
        raise

# No need to close global connection in request context
@app.teardown_appcontext
def close_db(error):
    """Cleanup on request end (global connection stays open during app lifecycle)"""
    pass

# API ROUTES

# Homepage route
@app.route('/')
def index():
    return render_template('zly_made(2).html')

#  Match Overview API (Li Ziyao)
@app.route('/api/match/team', methods=['POST'])
def api_get_matches_by_team():
    """Get match IDs by team name"""
    try:
        conn = get_db()
        data = request.json
        team_name = data.get('team_name', '').strip()
        
        if not team_name:
            return jsonify({'success': False, 'message': 'Please enter team name'}), 400
        
        # Get match IDs and player names using table join
        match_ids, player_names = get_team_matches_with_players(conn, team_name)
        
        if not match_ids:
            return jsonify({
                'success': False, 
                'message': f'No matches found for team {team_name}'
            }), 404
        
        return jsonify({
            'success': True,
            'team_name': team_name,
            'match_ids': match_ids,
            'player_names': player_names,
            'count': len(match_ids)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/match/<int:match_id>', methods=['GET'])
def api_get_match_detail(match_id):
    """Get detail info for a single match"""
    try:
        conn = get_db()
        match_data = get_match_detail(conn, match_id)
        
        if not match_data:
            return jsonify({'success': False, 'message': f'No match found for ID {match_id}'}), 404
        
        # Generate base match report HTML
        report_html = generate_match_report_html(conn, match_id)
        
        # Generate detailed match analysis report and chart
        match_analysis = get_match_details_analysis(conn, match_id)
        details_report_html = None
        chart_image = None
        if match_analysis:
            details_report_html = generate_match_details_report_html(match_analysis)
            chart_image = generate_match_details_chart(match_analysis, conn)
        
        return jsonify({
            'success': True,
            'match_id': match_id,
            'data': convert_numpy_to_python(match_data),
            'report_html': report_html,
            'details_report_html': details_report_html,
            'chart_image': chart_image
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  Agent Utilization Analysis API 
@app.route('/api/agent/<agent_name>', methods=['GET'])
def api_get_agent_util(agent_name):
    """Get agent's map utilization analysis"""
    try:
        conn = get_db()
        agent_name = agent_name.strip()
        
        if not agent_name:
            return jsonify({'success': False, 'message': 'Please enter agent name'}), 400
        
        agent_data = get_agent_utilization(conn, agent_name)
        
        if agent_data is None:
            return jsonify({'success': False, 'message': f'No agent found: {agent_name}'}), 404
        
        # Generate HTML report and chart
        report_html = generate_agent_report_html(
            agent_data['agent_name'],
            agent_data['total_utilization'],
            agent_data['level'],
            agent_data['top_3_maps']
        )
        
        chart_image = generate_agent_chart(agent_data['agent_name'], conn)
        
        return jsonify({
            'success': True,
            'agent_name': agent_data['agent_name'],
            'total_utilization': agent_data['total_utilization'],
            'level': agent_data['level'],
            'top_3_maps': agent_data['top_3_maps'],
            'report_html': report_html,
            'chart_image': chart_image
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  Player Performance Analysis API 
@app.route('/api/player/<player_name>', methods=['GET'])
def api_get_player_performance(player_name):
    """Get player performance analysis"""
    try:
        conn = get_db()
        player_name = player_name.strip()
        
        if not player_name:
            return jsonify({'success': False, 'message': 'Please enter player name'}), 400
        
        player_data = get_player_performance(conn, player_name)
        
        if player_data is None:
            return jsonify({'success': False, 'message': f'No player found: {player_name}'}), 404
        
        # Generate HTML report and chart
        report_html = generate_player_report_html(player_name, player_data)
        chart_image = generate_player_chart(player_name, conn)
        
        return jsonify({
            'success': True,
            'player_name': player_data['player_name'],
            'performance': {
                'multi_kill_ability': player_data['multi_kill_score'],
                'clutch_ability': player_data['clutch_total'],
                'objective_ability': player_data['plant_defuse_total'],
                'economy_management': player_data['total_econ']
            },
            'highlights': player_data['highlights'],
            'detailed_stats': player_data['stats'],
            'report_html': report_html,
            'chart_image': chart_image
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  Map Statistics API 
@app.route('/api/maps/<map_name>', methods=['GET'])
def api_get_map_stats(map_name):
    """Get map statistics and pie chart"""
    try:
        conn = get_db()
        map_name = map_name.strip()
        
        if not map_name:
            return jsonify({'success': False, 'message': 'Please enter map name'}), 400
        
        map_data = get_map_statistics(conn, map_name)
        
        if map_data is None:
            return jsonify({'success': False, 'message': f'No map found: {map_name}'}), 404
        
        # Generate pie chart
        chart_image = generate_map_stats_chart(
            map_data['map_name'],
            map_data['attack_win_rate'],
            map_data['defense_win_rate']
        )
        
        return jsonify({
            'success': True,
            'map_name': map_data['map_name'],
            'times_played': map_data['times_played'],
            'attack_win_rate': map_data['attack_win_rate'],
            'defense_win_rate': map_data['defense_win_rate'],
            'chart_image': chart_image
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  Get available agent list
@app.route('/api/agents', methods=['GET'])
def api_get_agents_list():
    """Get all available agent names"""
    try:
        conn = get_db()
        agents = pd.read_sql_query(
            "SELECT DISTINCT agent_name FROM agents_stats ORDER BY agent_name",
            conn
        )['agent_name'].tolist()
        
        return jsonify({
            'success': True,
            'agents': agents,
            'count': len(agents)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  Get all available team list
@app.route('/api/teams', methods=['GET'])
def api_get_teams_list():
    """Get all available team names"""
    try:
        conn = get_db()
        teams = pd.read_sql_query(
            "SELECT DISTINCT team_name FROM player_stats ORDER BY team_name",
            conn
        )['team_name'].tolist()
        
        return jsonify({
            'success': True,
            'teams': teams,
            'count': len(teams)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# Get all available player list
@app.route('/api/players', methods=['GET'])
def api_get_players_list():
    """Get all available player names"""
    try:
        conn = get_db()
        players = pd.read_sql_query(
            "SELECT DISTINCT player_name FROM player_stats ORDER BY player_name",
            conn
        )['player_name'].tolist()
        
        return jsonify({
            'success': True,
            'players': players,
            'count': len(players)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  CRUD - Get all matches
@app.route('/api/crud/matches', methods=['GET'])
def api_crud_get_all_matches():
    """Get all match overview data"""
    try:
        conn = get_db()
        limit = request.args.get('limit', type=int)
        
        if limit:
            matches = pd.read_sql_query(
                f"SELECT * FROM matches_overview LIMIT {limit}",
                conn
            )
        else:
            matches = pd.read_sql_query(
                "SELECT * FROM matches_overview",
                conn
            )
        
        return jsonify({
            'success': True,
            'data': convert_numpy_to_python(matches.to_dict('records')),
            'count': len(matches)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  CRUD - Query match by ID
@app.route('/api/crud/match/<int:match_id>', methods=['GET'])
def api_crud_get_match(match_id):
    """Query match by ID"""
    try:
        conn = get_db()
        match = pd.read_sql_query(
            "SELECT * FROM matches_overview WHERE match_id = ?",
            conn,
            params=[match_id]
        )
        
        if match.empty:
            return jsonify({'success': False, 'message': f'Match ID {match_id} not found'}), 404
        
        return jsonify({
            'success': True,
            'data': convert_numpy_to_python(match.to_dict('records')[0])
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  CRUD - Search by team keyword
@app.route('/api/crud/search-team', methods=['POST'])
def api_crud_search_team():
    """Search matches by team keyword"""
    try:
        conn = get_db()
        data = request.json
        keyword = data.get('keyword', '').strip()
        
        if not keyword:
            return jsonify({'success': False, 'message': 'Please enter team keyword'}), 400
        
        kw = f"%{keyword}%"
        matches = pd.read_sql_query(
            "SELECT * FROM matches_overview WHERE team_A LIKE ? OR team_B LIKE ?",
            conn,
            params=[kw, kw]
        )
        
        return jsonify({
            'success': True,
            'keyword': keyword,
            'data': convert_numpy_to_python(matches.to_dict('records')),
            'count': len(matches)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  CRUD - Export CSV
@app.route('/api/crud/export-csv', methods=['GET'])
def api_crud_export_csv():
    """Export match overview data as CSV"""
    try:
        conn = get_db()
        matches = pd.read_sql_query(
            "SELECT * FROM matches_overview",
            conn
        )
        
        # Create CSV bytes stream
        csv_buffer = io.StringIO()
        matches.to_csv(csv_buffer, index=False, encoding='utf-8')
        csv_bytes = io.BytesIO(csv_buffer.getvalue().encode('utf-8'))
        csv_bytes.seek(0)
        
        filename = f"matches_overview_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        return send_file(
            csv_bytes,
            mimetype='text/csv',
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# Advanced CRUD Endpoints 

@app.route('/api/crud/info', methods=['GET'])
def api_crud_get_info():
    """Get CRUD table column info"""
    try:
        conn = get_db()
        manager = MatchesOverviewManager(conn)
        info = manager.get_columns_info()
        
        return jsonify({
            'success': True,
            'columns': info['columns'],
            'match_id_col': info['match_id_col'],
            'team_a_col': info['team_a_col'],
            'team_b_col': info['team_b_col'],
            'match_time_col': info['match_time_col']
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/crud/insert', methods=['POST'])
def api_crud_insert():
    """Insert new match"""
    try:
        conn = get_db()
        manager = MatchesOverviewManager(conn)
        data = request.json
        
        result = manager.insert(**data)
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/crud/update/<int:match_id>', methods=['POST'])
def api_crud_update(match_id):
    """Update match info"""
    try:
        conn = get_db()
        manager = MatchesOverviewManager(conn)
        data = request.json
        
        result = manager.update(match_id, **data)
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/crud/delete/<int:match_id>', methods=['POST'])
def api_crud_delete(match_id):
    """Delete match record"""
    try:
        conn = get_db()
        manager = MatchesOverviewManager(conn)
        
        result = manager.delete(match_id)
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/crud/recent', methods=['GET'])
def api_crud_recent():
    """Query recent N matches"""
    try:
        conn = get_db()
        manager = MatchesOverviewManager(conn)
        n = request.args.get('n', 5, type=int)
        
        df = manager.recent_matches(n)
        
        return jsonify({
            'success': True,
            'data': convert_numpy_to_python(df.to_dict('records')),
            'count': len(df)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


#  Team & Player Comprehensive Analysis 

@app.route('/api/team-analysis/<team_name>', methods=['GET'])
def api_get_team_analysis(team_name):
    """Get team comprehensive analysis report"""
    try:
        conn = get_db()
        team_name = team_name.strip()
        
        if not team_name:
            return jsonify({'success': False, 'message': 'Please enter team name'}), 400
        
        report = generate_team_analysis_report(conn, team_name)
        chart = generate_team_chart(conn, team_name)
        
        return jsonify({
            'success': True,
            'team_name': team_name,
            'report_html': report,
            'chart_image': chart
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/player-query/<player_identifier>', methods=['GET'])
def api_query_player(player_identifier):
    """Query single player detailed info"""
    try:
        conn = get_db()
        player_identifier = player_identifier.strip()
        
        if not player_identifier:
            return jsonify({'success': False, 'message': 'Please enter player name or ID'}), 400
        
        player = find_player_with_sql(conn, player_identifier)
        
        if player is None:
            return jsonify({'success': False, 'message': f'No player found: {player_identifier}'}), 404
        
        league_avg = get_league_averages(conn)
        report = generate_player_query_report(player, league_avg)
        chart = generate_player_query_chart(conn, player.get('player_name'))
        
        return jsonify({
            'success': True,
            'player_name': player.get('player_name'),
            'report_html': report,
            'chart_image': chart
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# Health check
@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok', 'timestamp': datetime.now().isoformat()})


# ERROR HANDLERS 

@app.errorhandler(404)
def not_found(error):
    return jsonify({'success': False, 'message': 'Requested resource not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'success': False, 'message': 'Internal server error'}), 500


if __name__ == '__main__':
    init_app()
    app.run(debug=True, host='127.0.0.1', port=5000)