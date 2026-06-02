/**
 * 智学导师 - 前端主逻辑（精简版）
 * 主页 = 对话，功能页独立展开
 */

// ============== 状态 ==============
const STATE = {
    user: null,
    currentPage: 'chat',
    chatHistory: [],
    profile: null,
    quizData: null,
    quizAnswers: [],
};

// ============== API 工具 ==============
const API = {
    async request(url, opts = {}) {
        const cfg = {
            headers: { 'Content-Type': 'application/json' },
            ...opts,
        };
        try {
            const r = await fetch(url, cfg);
            const d = await r.json();
            if (!r.ok && !d.success) throw new Error(d.message || '请求失败');
            return d;
        } catch (e) { console.error('API:', url, e); throw e; }
    },
    get(url) { return this.request(url); },
    post(url, body) { return this.request(url, { method: 'POST', body: JSON.stringify(body) }); },
    put(url, body) { return this.request(url, { method: 'PUT', body: JSON.stringify(body) }); },
    del(url) { return this.request(url, { method: 'DELETE' }); },

    login(u, p) { return this.post('/api/auth/login', { username: u, password: p }); },
    register(u, p, r) { return this.post('/api/auth/register', { username: u, password: p, role: r }); },
    logout() { return this.post('/api/auth/logout'); },
    checkAuth() { return this.get('/api/auth/check'); },

    chat(msg, useRag = true) { return this.post('/api/agents/chat', { agent_id: 'orchestrator', message: msg, use_rag: useRag }); },
    generateResource(type, topic, difficulty) { return this.post('/api/agents/generate', { resource_type: type, topic, difficulty }); },
    planPath(subject, hours) { return this.post('/api/agents/plan-path', { subject, total_hours: hours }); },
    generateQuiz(subject, difficulty, count) { return this.post('/api/agents/generate-quiz', { subject, difficulty, num_questions: count }); },

    getProfile() { return this.get('/api/profile/'); },
    updateProfile(data) { return this.post('/api/profile/update', data); },
    profileChat(msg) { return this.post('/api/profile/chat', { message: msg }); },

    getPaths() { return this.get('/api/learning/paths'); },
    createPath(subject, hours) { return this.post('/api/learning/paths', { subject, total_hours: hours }); },
    getPath(id) { return this.get(`/api/learning/paths/${id}`); },
    completeNode(pathId, nodeId) { return this.post(`/api/learning/paths/${pathId}/nodes/${nodeId}/complete`); },

    getResources(type = '') { return this.get(`/api/resources/?type=${type}`); },
    getResource(id) { return this.get(`/api/resources/${id}`); },

    getRecords() { return this.get('/api/learning/records'); },
    getAssessments() { return this.get('/api/learning/assessments'); },

    getDashboard() { return this.get('/api/admin/dashboard'); },
    getUsers() { return this.get('/api/admin/users'); },
};

// ============== 认证 ==============
function switchLoginTab(tab) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('#loginForm, #registerForm').forEach(f => f.style.display = 'none');
    if (tab === 'login') {
        document.querySelector('.tab-btn:first-child').classList.add('active');
        document.getElementById('loginForm').style.display = 'block';
    } else {
        document.querySelector('.tab-btn:last-child').classList.add('active');
        document.getElementById('registerForm').style.display = 'block';
    }
}

async function doLogin() {
    const u = document.getElementById('loginUsername').value.trim();
    const p = document.getElementById('loginPassword').value;
    const err = document.getElementById('loginError');
    if (!u || !p) { err.textContent = '请输入用户名和密码'; return; }
    try {
        const r = await API.login(u, p);
        if (r.success) loginSuccess(r.user);
        else err.textContent = r.message || '登录失败';
    } catch (e) { err.textContent = '网络错误: ' + e.message; }
}

async function doRegister() {
    const u = document.getElementById('regUsername').value.trim();
    const p = document.getElementById('regPassword').value;
    const role = document.getElementById('regRole').value;
    const err = document.getElementById('registerError');
    if (!u || u.length < 2) { err.textContent = '用户名至少2个字符'; return; }
    if (!p || p.length < 6) { err.textContent = '密码至少6个字符'; return; }
    try {
        const r = await API.register(u, p, role);
        if (r.success) loginSuccess(r.user);
        else err.textContent = r.message || '注册失败';
    } catch (e) { err.textContent = '网络错误: ' + e.message; }
}

function loginSuccess(user) {
    STATE.user = user;
    document.getElementById('loginPage').style.display = 'none';
    document.getElementById('mainApp').style.display = 'flex';
    document.getElementById('topbarUser').textContent = user.username + '同学';
    if (user.role === 'admin') document.querySelector('.admin-only').style.display = 'flex';
}

async function doLogout() {
    try { await API.logout(); } catch (e) {}
    STATE.user = null;
    document.getElementById('mainApp').style.display = 'none';
    document.getElementById('loginPage').style.display = 'flex';
}

document.addEventListener('DOMContentLoaded', function() {
    fetch('/api/auth/check').then(r => r.json()).then(d => {
        if (d.authenticated && d.user) loginSuccess(d.user);
    }).catch(function(){});
});

// ============== 页面切换 ==============
function openPage(page) {
    STATE.currentPage = page;
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const target = document.getElementById('page-' + page);
    if (target) target.classList.add('active');
    switch (page) {
        case 'profile': loadProfile(); break;
        case 'path': loadPaths(); break;
        case 'resources': loadResources(); break;
        case 'records': loadRecords(); break;
        case 'admin': loadAdminDashboard(); break;
    }
}

function backToChat() {
    STATE.currentPage = 'chat';
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.getElementById('chatView').classList.add('active');
}

// ============== 对话 ==============
function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
}

async function sendMessage() {
    const input = document.getElementById('chatInput');
    const msg = input.value.trim();
    if (!msg) return;
    input.value = '';
    addMessage(msg, true);
    showTyping();
    try {
        const result = await API.chat(msg, true);
        removeTyping();
        addMessage(result.response || '暂无回复', false);
    } catch (e) {
        removeTyping();
        addMessage('网络错误，请检查连接。', false);
    }
}

function addMessage(text, isUser) {
    const container = document.getElementById('chatMessages');
    const div = document.createElement('div');
    div.className = 'msg' + (isUser ? ' user' : '');
    div.innerHTML = `
        <div class="msg-avatar"><i class="fas ${isUser ? 'fa-user' : 'fa-robot'}"></i></div>
        <div class="msg-content">
            <div class="msg-sender">${isUser ? '你' : '智学导师'}</div>
            <div class="msg-text">${renderMarkdown(text)}</div>
        </div>`;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

function showTyping() {
    const container = document.getElementById('chatMessages');
    const div = document.createElement('div');
    div.className = 'msg'; div.id = 'typingIndicator';
    div.innerHTML = `
        <div class="msg-avatar"><i class="fas fa-robot"></i></div>
        <div class="msg-content">
            <div class="msg-sender">智学导师</div>
            <div class="typing-dots"><span></span><span></span><span></span></div>
        </div>`;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

function removeTyping() {
    const el = document.getElementById('typingIndicator');
    if (el) el.remove();
}

function quickSend(text) {
    document.getElementById('chatInput').value = text;
    sendMessage();
}

// ============== 画像 ==============
async function loadProfile() {
    try {
        const result = await API.getProfile();
        const container = document.getElementById('profileOverview');
        if (!result.profile || !result.profile.dimensions || Object.keys(result.profile.dimensions).length === 0) {
            container.innerHTML = `<div class="empty-state"><p>画像尚未构建</p><p class="text-muted">通过下方对话让AI了解你</p></div>`;
            return;
        }
        STATE.profile = result.profile;
        const dims = result.profile.dimensions;
        let html = '<div class="profile-cards">';
        for (const [key, dim] of Object.entries(dims)) {
            const score = dim.score || 50;
            const color = score > 60 ? '#10B981' : score > 30 ? '#F59E0B' : '#EF4444';
            html += `<div class="profile-card">
                <div class="card-lbl">${dim.name}</div>
                <div class="card-val">${dim.value || '待完善'}</div>
                <div class="card-bar"><div class="card-bar-fill" style="width:${score}%;background:${color}"></div></div>
                <small class="text-muted">${dim.description || ''}</small>
            </div>`;
        }
        html += '</div>';
        container.innerHTML = html;
    } catch (e) { console.error('画像加载失败:', e); }
}

async function profileChat() {
    const input = document.getElementById('profileChatInput');
    const msg = input.value.trim();
    if (!msg) return;
    const box = document.getElementById('profileChatBox');
    box.innerHTML = `<div><strong>你:</strong> ${msg}</div><div class="typing-dots mt-1"><span></span><span></span><span></span></div>`;
    input.value = '';
    try {
        const result = await API.profileChat(msg);
        box.innerHTML = `<div><strong>你:</strong> ${msg}</div><div class="mt-1"><strong>AI:</strong> ${result.response}</div>`;
        loadProfile();
    } catch (e) {
        box.innerHTML = `<div class="text-danger">对话出错: ${e.message}</div>`;
    }
}

// ============== 学习路径 ==============
async function loadPaths() {
    try {
        const result = await API.getPaths();
        const container = document.getElementById('pathList');
        if (!result.paths || result.paths.length === 0) {
            container.innerHTML = '<div class="empty-state"><p>还没有学习路径</p><p class="text-muted">点击右上角"新建"创建你的第一条路径</p></div>';
            return;
        }
        container.innerHTML = '<div class="path-grid">' + result.paths.map(path => `
            <div class="path-card">
                <div class="d-flex" style="display:flex;justify-content:space-between;align-items:start">
                    <h5>${path.title}</h5>
                    <span class="badge" style="padding:2px 10px;border-radius:10px;font-size:12px;background:${path.status === 'completed' ? '#10B981' : path.status === 'active' ? '#4F46E5' : '#CBD5E1'};color:white">${path.status === 'active' ? '进行中' : path.status === 'completed' ? '已完成' : '已暂停'}</span>
                </div>
                <p class="text-muted" style="font-size:13px;margin:4px 0">${path.description || ''}</p>
                <div class="path-progress"><div class="path-progress-bar" style="width:${path.progress || 0}%"></div></div>
                <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--gray-500);margin-bottom:8px">
                    <span>进度 ${Math.round(path.progress || 0)}%</span>
                    <span>${path.completed_nodes || 0}/${path.total_nodes || 0} 节点</span>
                </div>
                <div class="path-nodes">${(path.nodes || []).map(node => `
                    <div class="path-node ${node.status === 'completed' ? 'completed' : node.status === 'in_progress' ? 'active' : ''}">
                        <div class="node-status"><i class="fas fa-${node.status === 'completed' ? 'check-circle' : node.status === 'in_progress' ? 'play-circle' : 'circle'}"></i></div>
                        <div class="node-content" style="flex:1">
                            <div class="node-title">${node.title}</div>
                            <div class="node-meta">${node.node_type === 'learn' ? '📖 学习' : node.node_type === 'practice' ? '✏️ 练习' : node.node_type === 'quiz' ? '📝 测验' : '🔄 复习'} · 预计${node.estimated_minutes || 30}分钟</div>
                        </div>
                        ${node.status === 'pending' ? `<button class="btn-sm" onclick="completeNode(${path.id},${node.id})">开始</button>` : ''}
                        ${node.status === 'in_progress' ? `<button class="btn-sm" style="background:var(--green)" onclick="completeNode(${path.id},${node.id})">完成</button>` : ''}
                    </div>
                `).join('')}</div>
            </div>
        `).join('') + '</div>';
    } catch (e) { console.error('路径加载失败:', e); }
}

function showCreatePathModal() { document.getElementById('createPathModal').style.display = 'flex'; }

async function createPath() {
    const subject = document.getElementById('pathSubject').value.trim();
    const hours = parseInt(document.getElementById('pathHours').value) || 40;
    if (!subject) { alert('请输入学习主题'); return; }
    closeModal('createPathModal');
    try {
        const result = await API.createPath(subject, hours);
        if (result.success) { loadPaths(); alert('学习路径创建成功！'); }
    } catch (e) { alert('创建失败: ' + e.message); }
}

async function completeNode(pathId, nodeId) {
    try { await API.completeNode(pathId, nodeId); loadPaths(); }
    catch (e) { alert('操作失败: ' + e.message); }
}

// ============== 学习资源 ==============
async function loadResources() {
    const type = document.getElementById('resourceTypeFilter')?.value || '';
    try {
        const result = await API.getResources(type);
        const container = document.getElementById('resourceList');
        if (!result.resources || result.resources.length === 0) {
            container.innerHTML = '<div class="empty-state"><p>还没有学习资源</p><p class="text-muted">点击右上角"生成"创建资源</p></div>';
            return;
        }
        const labels = { document: { label: '讲解文档', color: 'bg-primary' }, mindmap: { label: '思维导图', color: 'bg-success' }, exercise: { label: '练习题', color: 'bg-warning' }, video_script: { label: '视频脚本', color: 'bg-danger' }, code: { label: '代码案例', color: 'bg-info' }, reading: { label: '拓展阅读', color: 'bg-secondary' } };
        container.innerHTML = '<div class="resource-grid">' + result.resources.map(r => {
            const info = labels[r.resource_type] || { label: r.resource_type, color: 'bg-secondary' };
            return `<div class="resource-card" onclick="viewResource(${r.id})">
                <span class="type-badge" style="background:var(--primary-light);color:var(--primary)">${info.label}</span>
                <h6>${r.title || '未命名'}</h6>
                <div class="preview">${(r.content || '').substring(0, 100)}</div>
                <div class="meta"><span>${new Date(r.created_at).toLocaleDateString()}</span><span>👁 ${r.view_count || 0}</span></div>
            </div>`;
        }).join('') + '</div>';
    } catch (e) { console.error('资源加载失败:', e); }
}

function showGenerateModal() { document.getElementById('generateModal').style.display = 'flex'; }

async function generateResource() {
    const type = document.getElementById('genResourceType').value;
    const topic = document.getElementById('genTopic').value.trim();
    const diff = parseInt(document.getElementById('genDifficulty').value) || 3;
    if (!topic) { alert('请输入主题'); return; }
    closeModal('generateModal');
    try {
        const result = await API.generateResource(type, topic, diff);
        if (result.success) { loadResources(); alert('资源生成成功！'); }
        else { alert('生成失败: ' + (result.message || '未知错误')); }
    } catch (e) { alert('生成失败: ' + e.message); }
}

async function viewResource(id) {
    try {
        const result = await API.getResource(id);
        if (result.success) {
            const r = result.resource;
            document.getElementById('resourceModalTitle').textContent = r.title || '资源详情';
            document.getElementById('resourceModalContent').innerHTML = renderMarkdown(r.content || '无内容');
            document.getElementById('resourceModal').style.display = 'flex';
        }
    } catch (e) { console.error('资源详情失败:', e); }
}

// ============== 测验 ==============
async function startQuiz() {
    const subject = document.getElementById('quizSubject').value.trim() || '软件工程';
    const difficulty = document.getElementById('quizDifficulty').value;
    const count = parseInt(document.getElementById('quizCount').value) || 5;
    document.querySelector('.quiz-setup').innerHTML = '<div style="text-align:center;padding:32px"><i class="fas fa-spinner fa-spin" style="font-size:32px;color:var(--primary)"></i><p class="mt-2">AI正在生成测验题...</p></div>';
    try {
        const result = await API.generateQuiz(subject, difficulty, count);
        if (result.success && result.quiz && result.quiz.questions) {
            STATE.quizData = result.quiz;
            STATE.quizAnswers = [];
            renderQuiz();
        } else {
            document.querySelector('.quiz-setup').innerHTML = '<div style="text-align:center;padding:32px"><p class="text-danger">生成测验失败</p><button class="btn-primary mt-2" onclick="resetQuiz()">重试</button></div>';
        }
    } catch (e) {
        document.querySelector('.quiz-setup').innerHTML = `<div style="text-align:center;padding:32px"><p class="text-danger">${e.message}</p><button class="btn-primary mt-2" onclick="resetQuiz()">重试</button></div>`;
    }
}

function renderQuiz() {
    const quiz = STATE.quizData;
    document.getElementById('quizContent').style.display = 'block';
    let html = `<div style="background:white;border-radius:12px;padding:12px 16px;box-shadow:var(--shadow);margin-bottom:12px;display:flex;justify-content:space-between;align-items:center"><strong>${quiz.title || '测验'}</strong><span class="text-muted">共${quiz.questions.length}题</span></div>`;
    quiz.questions.forEach((q, idx) => {
        html += `<div class="question-card" id="q-${idx}">
            <div style="display:flex;justify-content:space-between;margin-bottom:6px"><strong>第${idx+1}题</strong><span style="font-size:12px;padding:2px 8px;border-radius:8px;background:var(--primary-light);color:var(--primary)">${q.type === 'choice' ? '选择题' : q.type === 'fill' ? '填空题' : q.type === 'essay' ? '简答题' : '编程题'}</span></div>
            <p style="margin-bottom:8px">${q.question}</p>
            ${q.options ? q.options.map((opt, oi) => `<div class="option-item" onclick="selectOption(${idx},${oi})" data-q="${idx}" data-opt="${oi}">${opt}</div>`).join('') : ''}
            ${!q.options ? `<textarea class="form-field" style="width:100%;padding:8px 12px;border:1px solid var(--gray-200);border-radius:8px" rows="3" onchange="saveAnswer(${idx},this.value)" placeholder="输入你的答案..."></textarea>` : ''}
        </div>`;
    });
    html += '<div style="text-align:center;margin-top:12px"><button class="btn-primary" onclick="submitQuiz()" style="padding:12px 32px">提交答案</button></div>';
    document.getElementById('quizContent').innerHTML = html;
}

function selectOption(qIdx, optIdx) {
    STATE.quizAnswers[qIdx] = optIdx;
    document.querySelectorAll(`.option-item[data-q="${qIdx}"]`).forEach(el => el.classList.remove('selected'));
    document.querySelectorAll(`.option-item[data-q="${qIdx}"][data-opt="${optIdx}"]`).forEach(el => el.classList.add('selected'));
}

function saveAnswer(idx, val) { STATE.quizAnswers[idx] = val; }

async function submitQuiz() {
    const quiz = STATE.quizData;
    let score = 0, total = 0;
    quiz.questions.forEach((q, idx) => {
        total += q.score || 10;
        if (q.options) {
            const correctIdx = q.options.findIndex(o => o.startsWith(q.answer?.charAt(0)));
            if (STATE.quizAnswers[idx] === correctIdx) { score += q.score || 10; document.querySelector(`#q-${idx} .option-item[data-opt="${STATE.quizAnswers[idx]}"]`)?.classList.add('correct'); }
            else if (STATE.quizAnswers[idx] !== undefined) { document.querySelector(`#q-${idx} .option-item[data-opt="${STATE.quizAnswers[idx]}"]`)?.classList.add('wrong'); if (correctIdx >= 0) document.querySelector(`#q-${idx} .option-item[data-opt="${correctIdx}"]`)?.classList.add('correct'); }
        }
    });
    const pct = Math.round((score / total) * 100);
    const c = document.getElementById('quizContent');
    c.innerHTML = `<div style="background:white;border-radius:12px;padding:24px;text-align:center;box-shadow:var(--shadow);margin-bottom:12px">
        <div style="font-size:40px;color:${pct >= 60 ? 'var(--green)' : 'var(--red)'}"><i class="fas ${pct >= 60 ? 'fa-trophy' : 'fa-redo'}"></i></div>
        <h3 style="margin:8px 0">得分: ${score}/${total} (${pct}%)</h3>
        <p class="text-muted">${pct >= 90 ? '太棒了！' : pct >= 60 ? '不错，继续加油！' : '需要多加复习哦！'}</p>
        <button class="btn-primary mt-2" onclick="resetQuiz()">重新测验</button>
    </div>` + c.innerHTML;
}

function resetQuiz() {
    STATE.quizData = null; STATE.quizAnswers = [];
    document.getElementById('quizContent').style.display = 'none';
    document.getElementById('quizContent').innerHTML = '';
    document.querySelector('.quiz-setup').innerHTML = `<div class="quiz-setup-body">
        <i class="fas fa-file-alt quiz-icon"></i>
        <h5>智能生成测验</h5>
        <p class="text-muted">AI会根据知识库和你的画像自动生成个性化测验</p>
        <div class="quiz-form">
            <div class="form-field"><label>科目</label><input type="text" id="quizSubject" value="软件工程" /></div>
            <div class="form-field"><label>难度</label><select id="quizDifficulty"><option value="easy">简单</option><option value="medium" selected>中等</option><option value="hard">困难</option></select></div>
            <div class="form-field"><label>题数</label><input type="number" id="quizCount" value="5" min="3" max="20" /></div>
        </div>
        <button class="btn-primary" onclick="startQuiz()">开始测验</button>
    </div>`;
}

// ============== 学习记录 ==============
async function loadRecords() {
    try {
        const [rr, resR, ar] = await Promise.all([API.getRecords(), API.getResources(), API.getAssessments()]);
        const records = rr.records || [];
        const resources = resR.resources || [];
        const assessments = ar.assessments || [];
        const today = new Date().toDateString();
        const todayRecords = records.filter(r => new Date(r.created_at).toDateString() === today);
        const avgScore = assessments.length > 0 ? Math.round(assessments.reduce((s, a) => s + (a.score || 0), 0) / assessments.length) : 0;
        document.getElementById('statTotalRecords').textContent = records.length;
        document.getElementById('statTodayRecords').textContent = todayRecords.length;
        document.getElementById('statResources').textContent = resources.length;
        document.getElementById('statAvgScore').textContent = avgScore;
        const icons = { chat: { icon: 'fa-comment', color: 'var(--primary)', bg: 'var(--primary-light)', label: '对话' }, view: { icon: 'fa-eye', color: 'var(--green)', bg: '#ECFDF5', label: '浏览' }, tutor: { icon: 'fa-lightbulb', color: 'var(--amber)', bg: '#FFFBEB', label: '辅导' }, complete: { icon: 'fa-check', color: 'var(--green)', bg: '#ECFDF5', label: '完成' }, generate: { icon: 'fa-wand-magic', color: '#8B5CF6', bg: '#F5F3FF', label: '生成' }, quiz: { icon: 'fa-pencil-alt', color: '#EC4899', bg: '#FDF2F8', label: '测验' } };
        const container = document.getElementById('recordsList');
        if (records.length === 0) { container.innerHTML = '<div class="empty-state"><p>暂无学习记录</p></div>'; return; }
        container.innerHTML = records.map(r => {
            const info = icons[r.action_type] || { icon: 'fa-circle', color: 'var(--gray-500)', bg: 'var(--gray-100)', label: r.action_type };
            return `<div class="record-item"><div class="record-icon" style="background:${info.bg};color:${info.color}"><i class="fas ${info.icon}"></i></div><div style="flex:1"><div style="font-size:14px">${info.label}</div><small class="text-muted">${new Date(r.created_at).toLocaleString()}</small></div>${r.score !== null ? `<span style="padding:2px 10px;border-radius:10px;background:var(--primary-light);color:var(--primary);font-size:13px">${r.score}分</span>` : ''}</div>`;
        }).join('');
    } catch (e) { console.error('记录加载失败:', e); }
}

// ============== 管理 ==============
async function loadAdminDashboard() {
    try {
        const result = await API.getDashboard();
        if (!result.success) { document.getElementById('adminDashboard').innerHTML = '<p class="text-danger">加载失败</p>'; return; }
        const d = result.data;
        document.getElementById('adminDashboard').innerHTML = `
            <div class="admin-grid">
                <div class="admin-card"><div class="card-icon" style="background:#EEF2FF;color:#4F46E5"><i class="fas fa-users"></i></div><h4>${d.users.total}</h4><div class="text-muted small">总用户 · 学生${d.users.students}人</div></div>
                <div class="admin-card"><div class="card-icon" style="background:#ECFDF5;color:#10B981"><i class="fas fa-book"></i></div><h4>${d.resources.total}</h4><div class="text-muted small">总学习资源</div></div>
                <div class="admin-card"><div class="card-icon" style="background:#FFFBEB;color:#F59E0B"><i class="fas fa-fire"></i></div><h4>${d.activity.today_records}</h4><div class="text-muted small">今日活跃 · ${d.users.today_active}人</div></div>
                <div class="admin-card"><div class="card-icon" style="background:#FEF2F2;color:#EF4444"><i class="fas fa-chart-line"></i></div><h4>${d.learning.avg_assessment_score}</h4><div class="text-muted small">平均评估分 · ${d.learning.total_assessments}次</div></div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
                <div style="background:white;border-radius:12px;padding:16px;box-shadow:var(--shadow)"><h6 style="margin-bottom:8px">资源类型分布</h6>${Object.entries(d.resources.type_distribution || {}).map(([t, c]) => `<div style="display:flex;justify-content:space-between;margin-bottom:4px"><span>${t}</span><span style="padding:1px 8px;border-radius:8px;background:var(--primary-light);color:var(--primary);font-size:13px">${c}</span></div>`).join('') || '<p class="text-muted" style="font-size:13px">暂无数据</p>'}</div>
                <div style="background:white;border-radius:12px;padding:16px;box-shadow:var(--shadow)"><h6 style="margin-bottom:8px">最近活动</h6>${(d.recent_activity || []).slice(0, 6).map(r => `<div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px"><span>用户#${r.user_id} · ${r.action_type}</span><span class="text-muted">${new Date(r.created_at).toLocaleTimeString()}</span></div>`).join('') || '<p class="text-muted" style="font-size:13px">暂无活动</p>'}</div>
            </div>`;
    } catch (e) { document.getElementById('adminDashboard').innerHTML = `<p class="text-danger">${e.message}</p>`; }
}

// ============== 弹窗 ==============
function closeModal(id) { document.getElementById(id).style.display = 'none'; }
// 点击遮罩关闭弹窗
document.addEventListener('click', function(e) {
    if (e.target.classList.contains('modal-overlay')) e.target.style.display = 'none';
});

// ============== Markdown ==============
function renderMarkdown(text) {
    if (typeof marked !== 'undefined' && marked.parse) {
        try { return marked.parse(text); } catch (e) {}
    }
    let s = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    s = s.replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>');
    s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
    s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/\n\n/g, '</p><p>').replace(/\n/g, '<br>');
    return '<p>' + s + '</p>';
}

// ============== 初始化 ==============
if (typeof marked !== 'undefined' && marked.use) {
    try { marked.use({ breaks: true, gfm: true }); } catch(e) {}
}

// 输入框自动高度
document.addEventListener('input', function(e) {
    if (e.target.tagName === 'TEXTAREA') {
        e.target.style.height = 'auto';
        e.target.style.height = Math.min(e.target.scrollHeight, 100) + 'px';
    }
});
