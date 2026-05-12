# SQL Queries from analysis_utils.py

## 数据库初始化

### 1. 加载所有数据表
```sql
SELECT * FROM performance_data
```

```sql
SELECT * FROM player_stats
```

```sql
SELECT * FROM agents_stats
```

```sql
SELECT * FROM matches_overview
```

---

## 比赛查询

### 2. 获取某队的所有比赛
```sql
SELECT match_id FROM matches_overview 
WHERE LOWER(team_A) = LOWER(?) OR LOWER(team_B) = LOWER(?)
```
**参数:** team_name, team_name

---

### 3. 获取单场比赛详情
```sql
SELECT * FROM matches_overview 
WHERE match_id = ?
```
**参数:** match_id

---

## 智能体分析

### 4. 检查智能体是否存在
```sql
SELECT agent_name FROM agents_stats 
WHERE LOWER(agent_name)=LOWER(?)
```
**参数:** agent_name

---

### 5. 获取智能体总使用率
```sql
SELECT total_utilization FROM agents_stats 
WHERE agent_name = ?
```
**参数:** agent_name

---

### 6. 获取智能体的地图使用率 (Top3)
```sql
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
```
**参数:** agent_name (重复7次)

---

## 玩家分析

### 7. 获取玩家性能统计
```sql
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
```
**参数:** player_name

---

## 队伍分析

### 8. 获取所有队伍
```sql
SELECT DISTINCT team_name FROM player_stats 
ORDER BY team_name
```

---

### 9. 获取队伍中的所有玩家
```sql
SELECT player_name, player_id, rating, acs FROM player_stats 
WHERE team_name = ? 
ORDER BY rating DESC
```
**参数:** team_name

---

### 10. 获取队伍关键指标
```sql
SELECT player_name, rating, acs, kd_ratio, kast FROM player_stats 
WHERE team_name = ? 
ORDER BY rating DESC
```
**参数:** team_name

---

### 11. 获取队伍分析数据
```sql
SELECT player_name, rating, acs, kd_ratio, kast FROM player_stats 
WHERE team_name = ? 
ORDER BY rating DESC
```
**参数:** team_name

---

## 玩家搜索

### 12. 按 ID 搜索玩家
```sql
SELECT * FROM player_stats 
WHERE player_id = [id]
```

---

### 13. 按名字模糊搜索玩家
```sql
SELECT * FROM player_stats 
WHERE player_name LIKE '%[identifier]%' COLLATE NOCASE
```

---

## 联赛数据

### 14. 获取联赛平均数据
```sql
SELECT AVG(acs) as avg_acs, AVG(kd_ratio) as avg_kd FROM player_stats
```

---

## 比赛详情分析

### 15. 获取比赛的队伍性能统计 (按队伍分组)
```sql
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
```
**参数:** match_id

---

### 16. 获取比赛中的玩家和智能体映射
```sql
SELECT DISTINCT 
    Team_name,
    Player_name,
    Agent_name
FROM performance_data
WHERE Match_ID = ?
```
**参数:** match_id

---

### 17. 获取比赛中的多杀类型分布
```sql
SELECT 
    Team_name,
    SUM(COALESCE("2K", 0)) AS k2,
    SUM(COALESCE("3K", 0)) AS k3,
    SUM(COALESCE("4K", 0)) AS k4,
    SUM(COALESCE("5K", 0)) AS k5
FROM performance_data
WHERE Match_ID = ?
GROUP BY Team_name
```
**参数:** match_id

---

## 图表生成

### 18. 获取智能体的地图数据 (用于生成柱状图)
```sql
SELECT Lotus, Abyss, Corrode, Ascent, Bind, Sunset, Haven
FROM agents_stats 
WHERE agent_name = ?
```
**参数:** agent_name

---

### 19. 获取玩家在各智能体上的多杀分数
```sql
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
```
**参数:** player_name

---

### 20. 获取玩家的聚合统计数据
```sql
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
```
**参数:** player_name

---

### 21. 获取队伍排行前5玩家的性能数据
```sql
SELECT player_name, acs, kd_ratio 
FROM player_stats 
WHERE team_name = ? 
ORDER BY acs DESC 
LIMIT 5
```
**参数:** team_name

---

### 22. 获取单个玩家的完整数据
```sql
SELECT * FROM player_stats 
WHERE player_name = ?
```
**参数:** player_name

---

## 总结

| 序号 | 功能 | 表 | 类型 |
|------|-----|-----|-----|
| 1-4 | 初始化数据 | 全部 | SELECT |
| 2-3 | 比赛查询 | matches_overview | SELECT |
| 4-6 | 智能体分析 | agents_stats | SELECT |
| 7 | 玩家性能 | performance_data | SELECT |
| 8-11 | 队伍分析 | player_stats | SELECT |
| 12-13 | 玩家搜索 | player_stats | SELECT |
| 14 | 联赛数据 | player_stats | SELECT |
| 15-17 | 比赛详情 | performance_data | SELECT |
| 18-22 | 图表数据 | agents_stats/performance_data/player_stats | SELECT |

**数据库:** `valorant_data.db`  
**所有查询:** SELECT 查询，无删除/更新/插入操作
