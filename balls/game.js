// 球球大作战游戏核心逻辑
class Game {
    constructor() {
        this.canvas = document.getElementById('gameCanvas');
        this.ctx = this.canvas.getContext('2d');
        this.setupCanvas();

        // 游戏状态
        this.isRunning = false;
        this.score = 0;
        this.worldSize = 3000;
        this.camera = { x: 0, y: 0 };

        // 实体
        this.player = null;
        this.foods = [];
        this.aiPlayers = [];
        this.particles = [];

        // 配置
        this.config = {
            initialMass: 10,
            foodCount: 200,
            aiCount: 15,
            maxSpeed: 5,
            speedFactor: 0.05,
            massGrowthRate: 0.1,
            foodMass: 1,
            aiNames: ['AI-小明', 'AI-小红', 'AI-大壮', 'AI-小美', 'AI-阿强', 'AI-阿珍', 'AI-小刚', 'AI-小丽', 'AI-阿杰', 'AI-小芳', 'AI-大伟', 'AI-婷婷', 'AI-小强', 'AI-小燕', 'AI-志强']
        };

        // 颜色调色板
        this.colors = [
            '#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A',
            '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E2',
            '#F8B739', '#52B788', '#FF6F61', '#6B5B95'
        ];

        this.setupEventListeners();
        this.init();
    }

    setupCanvas() {
        const container = document.getElementById('game-container');
        this.canvas.width = container.clientWidth;
        this.canvas.height = container.clientHeight;
    }

    init() {
        // 初始化食物
        this.generateFoods();

        // 初始化AI玩家
        this.generateAIPlayers();
    }

    generateFoods() {
        this.foods = [];
        for (let i = 0; i < this.config.foodCount; i++) {
            this.foods.push(this.createFood());
        }
    }

    createFood() {
        return {
            x: Math.random() * this.worldSize,
            y: Math.random() * this.worldSize,
            radius: 3 + Math.random() * 3,
            color: this.colors[Math.floor(Math.random() * this.colors.length)],
            mass: this.config.foodMass
        };
    }

    generateAIPlayers() {
        this.aiPlayers = [];
        for (let i = 0; i < this.config.aiCount; i++) {
            const ai = {
                x: Math.random() * this.worldSize,
                y: Math.random() * this.worldSize,
                radius: 10 + Math.random() * 20,
                color: this.colors[Math.floor(Math.random() * this.colors.length)],
                name: this.config.aiNames[i % this.config.aiNames.length],
                mass: 10 + Math.random() * 30,
                targetX: 0,
                targetY: 0,
                changeDirectionTimer: 0
            };
            this.aiPlayers.push(ai);
        }
    }

    createPlayer(name) {
        this.player = {
            x: this.worldSize / 2,
            y: this.worldSize / 2,
            radius: 10,
            color: '#00FF00',
            name: name || '玩家',
            mass: this.config.initialMass,
            targetX: this.worldSize / 2,
            targetY: this.worldSize / 2,
            speed: this.config.maxSpeed
        };
        this.updateMassDisplay();
    }

    setupEventListeners() {
        // 开始按钮
        document.getElementById('start-btn').addEventListener('click', () => {
            const nameInput = document.getElementById('player-name');
            const name = nameInput.value.trim() || '玩家';
            this.startGame(name);
        });

        // 重新开始按钮
        document.getElementById('restart-btn').addEventListener('click', () => {
            this.restartGame();
        });

        // 鼠标移动
        this.canvas.addEventListener('mousemove', (e) => {
            if (!this.isRunning || !this.player) return;

            const rect = this.canvas.getBoundingClientRect();
            const mouseX = e.clientX - rect.left;
            const mouseY = e.clientY - rect.top;

            // 将屏幕坐标转换为世界坐标
            this.player.targetX = mouseX + this.camera.x;
            this.player.targetY = mouseY + this.camera.y;
        });

        // 窗口大小调整
        window.addEventListener('resize', () => {
            this.setupCanvas();
        });
    }

    startGame(name) {
        document.getElementById('start-screen').classList.add('hidden');
        this.isRunning = true;
        this.score = 0;
        this.createPlayer(name);
        this.generateFoods();
        this.generateAIPlayers();
        this.gameLoop();
    }

    restartGame() {
        document.getElementById('game-over-screen').classList.add('hidden');
        this.startGame(this.player ? this.player.name : '玩家');
    }

    gameLoop() {
        if (!this.isRunning) return;

        this.update();
        this.render();

        requestAnimationFrame(() => this.gameLoop());
    }

    update() {
        if (!this.player) return;

        // 更新玩家
        this.updateEntity(this.player);

        // 更新AI
        this.aiPlayers.forEach(ai => {
            this.updateAI(ai);
            this.updateEntity(ai);
        });

        // 检测碰撞
        this.checkCollisions();

        // 更新相机（跟随玩家）
        this.updateCamera();

        // 生成新食物
        while (this.foods.length < this.config.foodCount) {
            this.foods.push(this.createFood());
        }

        // 更新粒子
        this.updateParticles();

        // 更新UI
        this.updateUI();
    }

    updateEntity(entity) {
        const dx = entity.targetX - entity.x;
        const dy = entity.targetY - entity.y;
        const distance = Math.sqrt(dx * dx + dy * dy);

        if (distance > 1) {
            const speed = this.getSpeedForMass(entity.mass);
            const moveDistance = Math.min(speed, distance);
            entity.x += (dx / distance) * moveDistance;
            entity.y += (dy / distance) * moveDistance;
        }

        // 边界限制
        entity.x = Math.max(entity.radius, Math.min(this.worldSize - entity.radius, entity.x));
        entity.y = Math.max(entity.radius, Math.min(this.worldSize - entity.radius, entity.y));
    }

    updateAI(ai) {
        ai.changeDirectionTimer--;

        if (ai.changeDirectionTimer <= 0) {
            // 随机选择新目标
            ai.targetX = Math.random() * this.worldSize;
            ai.targetY = Math.random() * this.worldSize;
            ai.changeDirectionTimer = 60 + Math.random() * 120;
        }

        // 如果玩家比AI小且距离较近，AI会追逐玩家
        if (this.player && this.player.mass < ai.mass * 0.9) {
            const dx = this.player.x - ai.x;
            const dy = this.player.y - ai.y;
            const distance = Math.sqrt(dx * dx + dy * dy);

            if (distance < 300) {
                ai.targetX = this.player.x;
                ai.targetY = this.player.y;
                ai.changeDirectionTimer = 30;
            }
        }

        // 如果AI比玩家大但距离太近，逃离
        if (this.player && this.player.mass > ai.mass * 1.1) {
            const dx = this.player.x - ai.x;
            const dy = this.player.y - ai.y;
            const distance = Math.sqrt(dx * dx + dy * dy);

            if (distance < 200) {
                ai.targetX = ai.x - dx;
                ai.targetY = ai.y - dy;
                ai.changeDirectionTimer = 30;
            }
        }
    }

    getSpeedForMass(mass) {
        return this.config.maxSpeed * Math.pow(this.config.speedFactor, mass / 100);
    }

    checkCollisions() {
        if (!this.player) return;

        // 玩家吃食物
        this.foods = this.foods.filter(food => {
            const dx = this.player.x - food.x;
            const dy = this.player.y - food.y;
            const distance = Math.sqrt(dx * dx + dy * dy);

            if (distance < this.player.radius + food.radius) {
                this.player.mass += food.mass * this.config.massGrowthRate;
                this.score += 10;
                this.createParticles(food.x, food.y, food.color, 3);
                return false;
            }
            return true;
        });

        // AI吃食物
        this.aiPlayers.forEach(ai => {
            this.foods = this.foods.filter(food => {
                const dx = ai.x - food.x;
                const dy = ai.y - food.y;
                const distance = Math.sqrt(dx * dx + dy * dy);

                if (distance < ai.radius + food.radius) {
                    ai.mass += food.mass * this.config.massGrowthRate;
                    this.createParticles(food.x, food.y, food.color, 3);
                    return false;
                }
                return true;
            });
        });

        // 玩家和AI的碰撞
        this.aiPlayers = this.aiPlayers.filter(ai => {
            const dx = this.player.x - ai.x;
            const dy = this.player.y - ai.y;
            const distance = Math.sqrt(dx * dx + dy * dy);
            const minDistance = this.player.radius + ai.radius;

            if (distance < minDistance) {
                if (this.player.mass > ai.mass * 1.1) {
                    // 玩家吃掉AI
                    const gainedMass = ai.mass * 0.8;
                    this.player.mass += gainedMass;
                    this.score += Math.floor(ai.mass * 10);
                    this.createParticles(ai.x, ai.y, ai.color, 20);
                    return false;
                } else if (ai.mass > this.player.mass * 1.1) {
                    // AI吃掉玩家
                    this.gameOver();
                    return true; // 保留AI，游戏结束处理
                }
            }
            return true;
        });
    }

    createParticles(x, y, color, count) {
        for (let i = 0; i < count; i++) {
            this.particles.push({
                x: x,
                y: y,
                vx: (Math.random() - 0.5) * 5,
                vy: (Math.random() - 0.5) * 5,
                radius: 1 + Math.random() * 3,
                color: color,
                life: 1
            });
        }
    }

    updateParticles() {
        this.particles = this.particles.filter(p => {
            p.x += p.vx;
            p.y += p.vy;
            p.life -= 0.02;
            p.radius *= 0.98;
            return p.life > 0;
        });
    }

    updateCamera() {
        if (!this.player) return;

        // 相机平滑跟随玩家
        const targetX = this.player.x - this.canvas.width / 2;
        const targetY = this.player.y - this.canvas.height / 2;

        this.camera.x += (targetX - this.camera.x) * 0.1;
        this.camera.y += (targetY - this.camera.y) * 0.1;

        // 相机边界
        this.camera.x = Math.max(0, Math.min(this.worldSize - this.canvas.width, this.camera.x));
        this.camera.y = Math.max(0, Math.min(this.worldSize - this.canvas.height, this.camera.y));
    }

    updateUI() {
        document.getElementById('score-value').textContent = this.score;
        document.getElementById('mass-value').textContent = Math.floor(this.player.mass);

        // 更新排行榜
        const allPlayers = [
            { name: this.player.name, mass: this.player.mass },
            ...this.aiPlayers.map(ai => ({ name: ai.name, mass: ai.mass }))
        ].sort((a, b) => b.mass - a.mass).slice(0, 10);

        const leaderboardList = document.getElementById('leaderboard-list');
        leaderboardList.innerHTML = allPlayers.map((p, i) =>
            `<li${i === 0 ? ' style="color: #ffd700; font-weight: bold;"' : ''}>${i + 1}. ${p.name} - ${Math.floor(p.mass)}</li>`
        ).join('');
    }

    updateMassDisplay() {
        if (this.player) {
            this.player.radius = Math.sqrt(this.player.mass) * 2;
        }
    }

    render() {
        // 清空画布
        this.ctx.fillStyle = '#1a1a2e';
        this.ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);

        // 绘制网格
        this.drawGrid();

        // 绘制世界边界
        this.drawBoundary();

        // 保存上下文
        this.ctx.save();

        // 应用相机变换
        this.ctx.translate(-this.camera.x, -this.camera.y);

        // 绘制食物
        this.foods.forEach(food => this.drawFood(food));

        // 绘制粒子
        this.particles.forEach(p => this.drawParticle(p));

        // 绘制AI玩家
        this.aiPlayers.forEach(ai => this.drawBall(ai, false));

        // 绘制玩家
        if (this.player) {
            this.drawBall(this.player, true);
        }

        // 恢复上下文
        this.ctx.restore();
    }

    drawGrid() {
        const gridSize = 50;
        this.ctx.strokeStyle = 'rgba(255, 255, 255, 0.05)';
        this.ctx.lineWidth = 1;

        const startX = Math.floor(this.camera.x / gridSize) * gridSize;
        const startY = Math.floor(this.camera.y / gridSize) * gridSize;
        const endX = startX + this.canvas.width + gridSize;
        const endY = startY + this.canvas.height + gridSize;

        for (let x = startX; x < endX; x += gridSize) {
            this.ctx.beginPath();
            this.ctx.moveTo(x, this.camera.y);
            this.ctx.lineTo(x, this.camera.y + this.canvas.height);
            this.ctx.stroke();
        }

        for (let y = startY; y < endY; y += gridSize) {
            this.ctx.beginPath();
            this.ctx.moveTo(this.camera.x, y);
            this.ctx.lineTo(this.camera.x + this.canvas.width, y);
            this.ctx.stroke();
        }
    }

    drawBoundary() {
        this.ctx.strokeStyle = '#FF0000';
        this.ctx.lineWidth = 5;
        this.ctx.strokeRect(this.camera.x, this.camera.y, this.canvas.width, this.canvas.height);

        // 绘制世界边缘
        this.ctx.strokeStyle = '#FF0000';
        this.ctx.lineWidth = 10;
        this.ctx.strokeRect(0, 0, this.worldSize, this.worldSize);
    }

    drawFood(food) {
        this.ctx.beginPath();
        this.ctx.arc(food.x, food.y, food.radius, 0, Math.PI * 2);
        this.ctx.fillStyle = food.color;
        this.ctx.fill();
        this.ctx.closePath();
    }

    drawParticle(particle) {
        this.ctx.beginPath();
        this.ctx.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
        this.ctx.fillStyle = particle.color;
        this.ctx.globalAlpha = particle.life;
        this.ctx.fill();
        this.ctx.globalAlpha = 1;
        this.ctx.closePath();
    }

    drawBall(entity, isPlayer) {
        // 绘制球体
        this.ctx.beginPath();
        this.ctx.arc(entity.x, entity.y, entity.radius, 0, Math.PI * 2);

        // 渐变填充
        const gradient = this.ctx.createRadialGradient(
            entity.x - entity.radius * 0.3,
            entity.y - entity.radius * 0.3,
            0,
            entity.x,
            entity.y,
            entity.radius
        );
        gradient.addColorStop(0, this.lightenColor(entity.color, 30));
        gradient.addColorStop(1, entity.color);

        this.ctx.fillStyle = gradient;
        this.ctx.fill();

        // 玩家绘制边框
        if (isPlayer) {
            this.ctx.strokeStyle = '#FFFFFF';
            this.ctx.lineWidth = 3;
            this.ctx.stroke();
        }

        this.ctx.closePath();

        // 绘制名字
        this.ctx.fillStyle = 'white';
        this.ctx.font = `bold ${Math.max(12, entity.radius * 0.4)}px Arial`;
        this.ctx.textAlign = 'center';
        this.ctx.textBaseline = 'middle';
        this.ctx.fillText(entity.name, entity.x, entity.y);

        // 显示质量
        this.ctx.font = `${Math.max(10, entity.radius * 0.3)}px Arial`;
        this.ctx.fillText(Math.floor(entity.mass), entity.x, entity.y + entity.radius * 0.5);
    }

    lightenColor(color, percent) {
        const num = parseInt(color.replace('#', ''), 16);
        const amt = Math.round(2.55 * percent);
        const R = (num >> 16) + amt;
        const G = (num >> 8 & 0x00FF) + amt;
        const B = (num & 0x0000FF) + amt;
        return '#' + (
            0x1000000 +
            (R < 255 ? R < 1 ? 0 : R : 255) * 0x10000 +
            (G < 255 ? G < 1 ? 0 : G : 255) * 0x100 +
            (B < 255 ? B < 1 ? 0 : B : 255)
        ).toString(16).slice(1);
    }

    gameOver() {
        this.isRunning = false;
        document.getElementById('final-score').textContent = this.score;
        document.getElementById('game-over-screen').classList.remove('hidden');
    }
}

// 启动游戏
window.addEventListener('DOMContentLoaded', () => {
    new Game();
});