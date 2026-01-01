/**
 * PDF Library Knowledge Base System
 * Main JavaScript Application
 */

const API_BASE = '/api';

// ============================================================
// Navigation
// ============================================================

document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', () => {
        const page = item.dataset.page;
        switchPage(page);
    });
});

function switchPage(pageName) {
    // Update nav
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.toggle('active', item.dataset.page === pageName);
    });

    // Update pages
    document.querySelectorAll('.page').forEach(page => {
        page.classList.toggle('active', page.id === `page-${pageName}`);
    });

    // Load data for specific pages
    if (pageName === 'dashboard') {
        loadStats();
    } else if (pageName === 'books') {
        loadBooks();
    } else if (pageName === 'cleaning') {
        loadCleaningOverview();
    } else if (pageName === 'ai-analysis') {
        loadRAGStats();
        fetchOllamaModels(); // 進入 AI 分析頁面時載入模型
    } else if (pageName === 'settings') {
        updateSystemStatus();
    }
}

// ============================================================
// API Helpers
// ============================================================

async function apiGet(endpoint) {
    const response = await fetch(`${API_BASE}${endpoint}`);
    if (!response.ok) {
        throw new Error(`API Error: ${response.status}`);
    }
    return response.json();
}

async function apiPost(endpoint, data) {
    const response = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(data)
    });
    if (!response.ok) {
        throw new Error(`API Error: ${response.status}`);
    }
    return response.json();
}

// ============================================================
// Dashboard
// ============================================================

async function loadStats() {
    try {
        const stats = await apiGet('/books/stats');

        document.getElementById('stat-total-books').textContent = stats.total_books;
        document.getElementById('stat-total-pages').textContent = stats.total_pages;
        document.getElementById('stat-ocr-extracted').textContent = stats.ocr_extracted;
        document.getElementById('stat-cleaned').textContent = stats.basic_cleaned;

        // 更新進度條
        updateProgressBars(stats);
    } catch (error) {
        console.error('Failed to load stats:', error);
    }
}

async function updateProgressBars(stats) {
    const totalBooks = stats.total_books || 0;

    // OCR 進度
    const ocrProgress = totalBooks > 0 ? (stats.ocr_extracted / totalBooks * 100) : 0;
    document.getElementById('progress-ocr').style.width = ocrProgress + '%';
    document.getElementById('progress-ocr-text').textContent = `${stats.ocr_extracted} / ${totalBooks}`;

    // Meilisearch 進度
    const meiliProgress = totalBooks > 0 ? (stats.meilisearch_indexed / totalBooks * 100) : 0;
    document.getElementById('progress-meili').style.width = meiliProgress + '%';
    document.getElementById('progress-meili-text').textContent = `${stats.meilisearch_indexed} / ${totalBooks}`;

    // RAG 進度
    const ragProgress = totalBooks > 0 ? (stats.faiss_indexed / totalBooks * 100) : 0;
    document.getElementById('progress-rag').style.width = ragProgress + '%';
    document.getElementById('progress-rag-text').textContent = `${stats.faiss_indexed} / ${totalBooks}`;
}

async function turboProcessAll() {
    const btn = document.getElementById('btn-turbo');
    if (!confirm('🚀 將依序執行：\n1. 所有未處理書籍的 OCR 提取\n2. 全新建立搜尋索引 (Meilisearch)\n3. 全新建立 AI 向量索引 (FAISS)\n\n這可能需要較長時間，確定要開始嗎？')) {
        return;
    }

    try {
        const originalText = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '⏳ 任務排程中...';

        const result = await apiPost('/books/turbo-all', {});
        alert(result.message);
    } catch (error) {
        alert('啟動全自動索引失敗: ' + error.message);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '🚀 一鍵全自動入庫';
        }
    }
}

async function indexAllMeilisearch() {
    const btn = document.getElementById('btn-index-ms');
    try {
        // 詢問是否強制重新索引
        let url = '/search/index-all';
        if (confirm('是否要重新索引所有書籍？（這將更新已存內容，例如套用繁簡轉換）')) {
            url += '?force=true';
        }

        const originalText = btn.textContent;
        btn.disabled = true;
        btn.textContent = '⏳ 索引中...';

        const result = await apiPost(url, {});
        alert(`✅ 搜尋索引完成！已索引 ${result.books_indexed} 本書，${result.pages_indexed} 頁`);
        loadStats();
    } catch (error) {
        alert('建立搜尋索引失敗: ' + error.message);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.textContent = '🔍 建立搜尋索引';
        }
    }
}

async function indexAllRAG() {
    const btn = document.getElementById('btn-index-rag');
    try {
        // 詢問是否強制重新索引
        let url = '/rag/index-all';
        if (confirm('是否要「清除舊索引」並重新建立 AI 索引？')) {
            url += '?force=true';
        }

        const originalText = btn.textContent;
        btn.disabled = true;
        btn.textContent = '⏳ AI 索引中...';

        const result = await apiPost(url, {});
        // 注意：rag API 返回的是 books_indexed 而不是 indexed
        const count = result.books_indexed !== undefined ? result.books_indexed : (result.indexed || 0);
        alert(`✅ AI 索引完成！已索引 ${count} 本書`);
        loadStats();
    } catch (error) {
        alert('建立 AI 索引失敗: ' + error.message);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.textContent = '🤖 建立 AI 索引';
        }
    }
}

// ============================================================
// Books Management
// ============================================================

let currentBooks = [];
let currentPage = 0;
const pageSize = 20;

async function loadBooks(page = 0) {
    if (document.getElementById('books-tree-view').classList.contains('hidden')) {
        try {
            const skip = page * pageSize;
            const books = await apiGet(`/books/?skip=${skip}&limit=${pageSize}`);
            currentBooks = books;
            currentPage = page;

            renderBooksTable(books);
        } catch (error) {
            console.error('Failed to load books:', error);
        }
    } else {
        loadBookTree();
    }
}

let currentBookView = 'list';

function switchBookView(view) {
    currentBookView = view;
    const listBtn = document.getElementById('btn-view-list');
    const treeBtn = document.getElementById('btn-view-tree');
    const listView = document.getElementById('books-list-view');
    const treeView = document.getElementById('books-tree-view');

    if (view === 'list') {
        listBtn.classList.add('active');
        treeBtn.classList.remove('active');
        listView.classList.remove('hidden');
        treeView.classList.add('hidden');
        loadBooks(currentPage);
    } else {
        listBtn.classList.remove('active');
        treeBtn.classList.add('active');
        listView.classList.add('hidden');
        treeView.classList.remove('hidden');
        loadBookTree();
    }
}

async function loadBookTree() {
    const container = document.getElementById('book-tree-container');
    container.innerHTML = '<p class="placeholder">正在載入目錄結構...</p>';

    try {
        const treeData = await apiGet('/books/tree');
        if (!treeData || treeData.length === 0) {
            container.innerHTML = '<p class="placeholder">尚未匯入任何書籍</p>';
            return;
        }

        container.innerHTML = '';
        const treeRoot = renderTreeNodes(treeData);
        container.appendChild(treeRoot);
    } catch (error) {
        container.innerHTML = `<p class="error-message">載入失敗: ${error.message}</p>`;
    }
}

function renderTreeNodes(nodes) {
    const ul = document.createElement('div');
    ul.className = 'tree-children';

    nodes.forEach(node => {
        const nodeEl = document.createElement('div');
        nodeEl.className = 'tree-node';

        const isFolder = node.type === 'folder';
        const icon = isFolder ? '📁' : '📄';

        let metaHtml = '';
        if (node.type === 'book') {
            const qualityClass = node.quality_score >= 80 ? 'quality-high' : (node.quality_score >= 40 ? 'quality-medium' : 'quality-low');
            metaHtml = `
                <div class="tree-node-meta">
                    <span class="tree-badge ${node.ocr_extracted ? 'ocr-done' : 'ocr-none'}" title="OCR 提取">OCR</span>
                    <span class="tree-badge ${node.basic_cleaned ? 'ocr-done' : 'ocr-none'}" title="清洗狀態">清</span>
                    <span class="tree-badge ${node.meilisearch_indexed ? 'ocr-done' : 'ocr-none'}" title="搜尋索引">搜</span>
                    <span class="tree-badge ${node.faiss_indexed ? 'ocr-done' : 'ocr-none'}" title="AI 索引">A</span>
                    ${node.quality_score ? `<span class="quality-badge ${qualityClass}">${node.quality_score.toFixed(0)}%</span>` : ''}
                </div>
            `;
        }

        nodeEl.innerHTML = `
            <div class="tree-node-content" onclick="${node.type === 'book' ? `showBookDetail('${node.book_id}')` : ''}">
                <span class="tree-node-icon">${icon}</span>
                <span class="tree-node-name">${node.name}</span>
                ${metaHtml}
            </div>
        `;

        if (isFolder && node.children && node.children.length > 0) {
            const children = renderTreeNodes(node.children);
            nodeEl.appendChild(children);
        }

        ul.appendChild(nodeEl);
    });

    return ul;
}

function renderBooksTable(books) {
    const tbody = document.getElementById('books-table-body');

    if (books.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="6" style="text-align: center; padding: 48px; color: var(--text-secondary);">
                    尚未匯入任何書籍<br>
                    <button class="btn btn-primary" style="margin-top: 16px;" onclick="showScanModal()">
                        📂 掃描目錄匯入
                    </button>
                </td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = books.map(book => `
        <tr>
            <td>${book.title}</td>
            <td>${book.total_pages || '-'}</td>
            <td>${renderQuality(book.quality_score)}</td>
            <td><span class="status-dot ${book.ocr_extracted ? 'yes' : 'no'}" title="OCR 提取"></span></td>
            <td><span class="status-dot ${book.basic_cleaned ? 'yes' : 'no'}" title="清理狀態"></span></td>
            <td><span class="status-dot ${book.meilisearch_indexed ? 'yes' : 'no'}" title="搜尋索引"></span></td>
            <td><span class="status-dot ${book.faiss_indexed ? 'yes' : 'no'}" title="AI 索引"></span></td>
            <td>
                ${!book.ocr_extracted ?
            `<button class="btn btn-secondary" onclick="extractBook('${book.id}')">提取 OCR</button>` :
            `<button class="btn btn-secondary" onclick="viewBook('${book.id}')">查看</button>`
        }
            </td>
        </tr>
    `).join('');
}

function renderQuality(score) {
    if (score === null || score === undefined) return '-';
    // 假設 score 是 0-100
    const stars = Math.round(score / 20); // 100分 = 5星, 80分 = 4星...
    const count = Math.max(0, Math.min(5, stars));
    return '<span class="quality-stars">' + '★'.repeat(count) + '☆'.repeat(5 - count) + '</span>';
}

async function extractBook(bookId) {
    try {
        await apiPost(`/books/${bookId}/extract`, {});
        alert('OCR 提取已開始，請稍候...');
        setTimeout(() => loadBooks(currentPage), 2000);
    } catch (error) {
        alert('提取失敗: ' + error.message);
    }
}

async function extractAllBooks() {
    const btn = document.getElementById('btn-extract-all');
    if (!confirm('確定要提取所有未處理書籍的 OCR？這可能需要一段時間。')) {
        return;
    }

    try {
        const originalText = btn.textContent;
        btn.disabled = true;
        btn.textContent = '⏳ OCR 處理中...';

        const result = await apiPost('/books/extract-all', {});
        alert(result.message);
    } catch (error) {
        alert('提取失敗: ' + error.message);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.textContent = '⚙️ 提取所有 OCR';
        }
    }
}

function viewBook(bookId) {
    // 開啟書籍詳情視窗
    showBookDetail(bookId);
}

async function showBookDetail(bookId) {
    try {
        const book = await apiGet(`/books/${bookId}`);
        const pages = await apiGet(`/books/${bookId}/pages?limit=20`);

        const modal = document.createElement('div');
        modal.className = 'modal active';
        modal.id = 'book-detail-modal';
        modal.innerHTML = `
            <div class="modal-content" style="max-width: 700px;">
                <div class="modal-header">
                    <h3>📖 ${book.title}</h3>
                    <button class="modal-close" onclick="closeBookDetail()">&times;</button>
                </div>
                <div class="modal-body">
                    <div class="book-info">
                        <p><strong>檔案路徑:</strong> <code>${book.file_path}</code></p>
                        <p><strong>總頁數:</strong> ${book.total_pages || 0} 頁</p>
                        <p><strong>平均品質:</strong> ${book.quality_score ? book.quality_score.toFixed(1) + '%' : '-'}</p>
                    </div>

                    <div class="modal-tabs">
                        <div class="modal-tab active" id="tab-pages" onclick="switchBookDetailTab('pages')">📄 頁面清單</div>
                        <div class="modal-tab" id="tab-chunks" onclick="switchBookDetailTab('chunks', '${book.id}')">🤖 RAG 分塊</div>
                    </div>

                    <div id="book-detail-pages">
                        ${pages.length > 0 ? `
                            <div class="page-list" style="max-height: 400px; overflow-y: auto;">
                                ${pages.map(page => `
                                    <div class="page-item" style="padding: 12px; margin: 8px 0; background: var(--background); border-radius: 8px; cursor: pointer;" onclick="openPdfPage('${book.file_path.replace(/\\/g, '\\\\')}', ${page.page_number})">
                                        <strong>第 ${page.page_number} 頁</strong>
                                        <span style="color: var(--text-secondary); margin-left: 8px;">品質: ${page.quality_score ? page.quality_score.toFixed(1) + '%' : '-'}</span>
                                        <p style="font-size: 0.875rem; color: var(--text-secondary); margin-top: 8px; line-height: 1.5;">
                                            ${(page.clean_content || page.raw_content || '').substring(0, 150)}...
                                        </p>
                                    </div>
                                `).join('')}
                            </div>
                        ` : '<p style="color: var(--text-secondary);">尚未提取 OCR 內容</p>'}
                    </div>

                    <div id="book-detail-chunks" class="hidden">
                        <div id="chunks-list" style="max-height: 400px; overflow-y: auto;">
                            <p class="placeholder">正在模擬分塊中...</p>
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="closeBookDetail()">關閉</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    } catch (error) {
        alert('載入書籍失敗: ' + error.message);
    }
}

function switchBookDetailTab(tab, bookId) {
    const tabs = document.querySelectorAll('.modal-tab');
    tabs.forEach(t => t.classList.remove('active'));
    document.getElementById(`tab-${tab}`).classList.add('active');

    const pagesView = document.getElementById('book-detail-pages');
    const chunksView = document.getElementById('book-detail-chunks');

    if (tab === 'pages') {
        pagesView.classList.remove('hidden');
        chunksView.classList.add('hidden');
    } else {
        pagesView.classList.add('hidden');
        chunksView.classList.remove('hidden');
        if (bookId) loadRAGChunks(bookId);
    }
}

async function loadRAGChunks(bookId) {
    const list = document.getElementById('chunks-list');
    try {
        const chunks = await apiGet(`/books/${bookId}/chunks`);
        if (!chunks || chunks.length === 0) {
            list.innerHTML = '<p class="placeholder">尚未有分塊內容 (可能 OCR 尚未提取)</p>';
            return;
        }

        list.innerHTML = chunks.map(chunk => `
            <div class="chunk-container">
                <div class="chunk-header">
                    <span>#${chunk.chunk_index + 1}</span>
                    <span>第 ${chunk.page_number} 頁</span>
                </div>
                <div class="chunk-content">${chunk.content}</div>
                <div class="chunk-meta">長度: ${chunk.length} 字</div>
            </div>
        `).join('');
    } catch (error) {
        list.innerHTML = `<p class="error-message">載入分塊失敗: ${error.message}</p>`;
    }
}

function closeBookDetail() {
    const modal = document.getElementById('book-detail-modal');
    if (modal) modal.remove();
}

// ============================================================
// Scan Directory
// ============================================================

let scannedBooks = [];

function showScanModal() {
    document.getElementById('scan-modal').classList.add('active');
    document.getElementById('scan-result').classList.add('hidden');
    document.getElementById('scan-btn').classList.remove('hidden');
    document.getElementById('import-btn').classList.add('hidden');
    scannedBooks = [];
}

function closeScanModal() {
    document.getElementById('scan-modal').classList.remove('active');
}

async function scanDirectory() {
    const directory = document.getElementById('scan-directory').value.trim();
    const scanBtn = document.getElementById('scan-btn');

    if (!directory) {
        alert('請輸入目錄路徑');
        return;
    }

    // Set loading state
    const originalText = scanBtn.textContent;
    scanBtn.disabled = true;
    scanBtn.textContent = '📋 掃描中，請稍候...';

    try {
        const result = await apiPost('/books/scan', { directory });

        document.getElementById('scan-total').textContent = result.total_found;
        document.getElementById('scan-new').textContent = result.new_books;
        document.getElementById('scan-existing').textContent = result.existing_books;

        document.getElementById('scan-result').classList.remove('hidden');

        if (result.new_books > 0) {
            scannedBooks = result.books;
            scanBtn.classList.add('hidden');
            document.getElementById('import-btn').classList.remove('hidden');
        } else {
            alert('掃描完成，沒有發現新的書籍。');
        }
    } catch (error) {
        alert('掃描失敗: ' + error.message);
    } finally {
        scanBtn.disabled = false;
        scanBtn.textContent = originalText;
    }
}

async function importBooks() {
    if (scannedBooks.length === 0) {
        alert('沒有可匯入的書籍');
        return;
    }

    try {
        const result = await apiPost('/books/import', scannedBooks);
        alert(result.message);
        closeScanModal();
        loadBooks();
        loadStats();
    } catch (error) {
        alert('匯入失敗: ' + error.message);
    }
}

// ============================================================
// Search
// ============================================================

async function performSearch() {
    const query = document.getElementById('search-input').value.trim();

    if (!query) {
        return;
    }

    const resultsContainer = document.getElementById('search-results');
    resultsContainer.innerHTML = '<div class="loading"></div>';

    try {
        const result = await apiGet(`/search/?q=${encodeURIComponent(query)}&limit=50`);

        if (result.hits.length === 0) {
            resultsContainer.innerHTML = `
                <div class="no-results">
                    <p>找不到符合「${query}」的結果</p>
                </div>
            `;
            return;
        }

        resultsContainer.innerHTML = `
            <div class="search-meta">
                找到 ${result.total} 個結果（${result.processing_time_ms}ms）
            </div>
            ${result.hits.map(hit => `
                <div class="search-result-item" onclick="openPreviewModal('${hit.book_id}', '${hit.book_title.replace(/'/g, "\\'")}', ${hit.page_number})">
                    <h4>${hit.book_title}</h4>
                    <div class="meta">第 ${hit.page_number} 頁 / 共 ${hit.total_pages} 頁</div>
                    <div class="snippet">${hit.highlighted_content || hit.clean_content.substring(0, 200)}...</div>
                </div>
            `).join('')}
        `;
    } catch (error) {
        if (error.message.includes('503')) {
            resultsContainer.innerHTML = `
                <div class="error-message">
                    <p>⚠️ Meilisearch 服務未啟動</p>
                    <p style="font-size: 0.875rem; color: var(--text-secondary);">
                        請先在專案目錄執行 <code>meilisearch.exe</code>
                    </p>
                </div>
            `;
        } else {
            resultsContainer.innerHTML = `
                <div class="error-message">
                    <p>搜尋失敗: ${error.message}</p>
                </div>
            `;
        }
    }
}

function openPdfPage(filePath, pageNumber) {
    // 使用瀏覽器開啟本地 PDF 並跳轉到指定頁面
    // 注意：由於安全限制，瀏覽器無法直接開啟本地檔案
    // 這裡提供檔案路徑讓用戶手動開啟

    const modal = document.createElement('div');
    modal.className = 'modal active';
    modal.innerHTML = `
        <div class="modal-content">
            <div class="modal-header">
                <h3>📄 開啟 PDF</h3>
                <button class="modal-close" onclick="this.closest('.modal').remove()">&times;</button>
            </div>
            <div class="modal-body">
                <p><strong>檔案路徑：</strong></p>
                <code style="word-break: break-all;">${filePath}</code>
                <p style="margin-top: 16px;"><strong>頁碼：</strong> 第 ${pageNumber} 頁</p>
                <p style="margin-top: 16px; color: var(--text-secondary); font-size: 0.875rem;">
                    請手動開啟 PDF 檔案並跳轉到指定頁碼。<br>
                    或複製路徑到檔案總管開啟。
                </p>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="this.closest('.modal').remove()">關閉</button>
                <button class="btn btn-primary" onclick="copyToClipboard('${filePath.replace(/\\/g, '\\\\')}'); this.textContent='已複製!';">
                    📋 複製路徑
                </button>
            </div>
        </div>
    `;
    document.body.appendChild(modal);
}

function copyToClipboard(text) {
    navigator.clipboard.writeText(text);
}

// Handle Enter key in search
document.getElementById('search-input')?.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        performSearch();
    }
});

// ============================================================
// Cleaning Management
// ============================================================

async function loadCleaningOverview() {
    try {
        // Load quality overview
        const overview = await apiGet('/cleaning/overview');

        document.getElementById('quality-excellent').textContent = overview.quality_distribution.excellent;
        document.getElementById('quality-good').textContent = overview.quality_distribution.good;
        document.getElementById('quality-fair').textContent = overview.quality_distribution.fair;
        document.getElementById('quality-poor').textContent = overview.quality_distribution.poor;

        // Load rules
        await loadCleaningRules();

        // Load books needing cleaning
        if (overview.needs_cleaning > 0) {
            await loadBooksNeedingCleaning();
        }
    } catch (error) {
        console.error('Failed to load cleaning overview:', error);
    }
}

async function loadCleaningRules() {
    try {
        const rules = await apiGet('/cleaning/rules');
        const tbody = document.getElementById('rules-table-body');

        if (rules.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="3" style="text-align: center; padding: 24px; color: var(--text-secondary);">
                        尚無規則
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = rules.map(rule => `
            <tr>
                <td><code>${rule.wrong}</code></td>
                <td><code>${rule.correct}</code></td>
                <td>${rule.note || '-'}</td>
            </tr>
        `).join('');
    } catch (error) {
        console.error('Failed to load rules:', error);
    }
}

async function loadBooksNeedingCleaning() {
    try {
        const books = await apiGet('/cleaning/books?quality=poor&limit=10');
        const container = document.getElementById('books-need-cleaning');

        if (books.length === 0) {
            container.innerHTML = '<p class="placeholder">沒有需要清理的書籍</p>';
            return;
        }

        container.innerHTML = `
            <table class="books-table">
                <thead>
                    <tr>
                        <th>書名</th>
                        <th>頁數</th>
                        <th>品質</th>
                        <th>操作</th>
                    </tr>
                </thead>
                <tbody>
                    ${books.map(book => `
                        <tr>
                            <td>${book.title}</td>
                            <td>${book.total_pages}</td>
                            <td>${renderQuality(book.quality_score)}</td>
                            <td>
                                <button class="btn btn-secondary" onclick="recleanBook('${book.id}')">
                                    🧹 重新清理
                                </button>
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } catch (error) {
        console.error('Failed to load books needing cleaning:', error);
    }
}

async function recleanBook(bookId) {
    if (!confirm('確定要重新清理此書籍？')) return;

    try {
        const result = await apiPost(`/cleaning/books/${bookId}/reclean`, {});
        alert(result.message);
        loadCleaningOverview();
    } catch (error) {
        alert('清理失敗: ' + error.message);
    }
}

function showAddRuleModal() {
    const modal = document.createElement('div');
    modal.className = 'modal active';
    modal.id = 'add-rule-modal';
    modal.innerHTML = `
        <div class="modal-content">
            <div class="modal-header">
                <h3>➕ 新增錯字規則</h3>
                <button class="modal-close" onclick="this.closest('.modal').remove()">&times;</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label>錯字</label>
                    <input type="text" id="new-rule-wrong" placeholder="例如: 霸求">
                </div>
                <div class="form-group">
                    <label>正確</label>
                    <input type="text" id="new-rule-correct" placeholder="例如: 需求">
                </div>
                <div class="form-group">
                    <label>備註 (選填)</label>
                    <input type="text" id="new-rule-note" placeholder="例如: 需 常被誤認為 霸">
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="this.closest('.modal').remove()">取消</button>
                <button class="btn btn-primary" onclick="addNewRule()">新增</button>
            </div>
        </div>
    `;
    document.body.appendChild(modal);
}

async function addNewRule() {
    const wrong = document.getElementById('new-rule-wrong').value.trim();
    const correct = document.getElementById('new-rule-correct').value.trim();
    const note = document.getElementById('new-rule-note').value.trim();

    if (!wrong || !correct) {
        alert('請輸入錯字和正確的字');
        return;
    }

    try {
        const result = await apiPost('/cleaning/rules', { wrong, correct, note });
        alert(result.message);
        document.getElementById('add-rule-modal').remove();
        loadCleaningRules();
    } catch (error) {
        alert('新增失敗: ' + error.message);
    }
}

// ============================================================
// Settings
// ============================================================

async function reloadRules() {
    try {
        const result = await apiPost('/cleaning/rules/reload', {});
        alert(result.message);
        loadCleaningRules();
    } catch (error) {
        alert('重新載入失敗: ' + error.message);
    }
}

// ============================================================
// AI Analysis (RAG)
// ============================================================

// ============================================================
// AI Analysis
// ============================================================

async function fetchOllamaModels() {
    const modelSelect = document.getElementById('llm-model');
    if (!modelSelect) return;

    try {
        const result = await apiGet('/system/ollama-models');
        if (result.models && result.models.length > 0) {
            modelSelect.innerHTML = result.models.map(m =>
                `<option value="${m}">${m}</option>`
            ).join('');
        } else {
            modelSelect.innerHTML = '<option value="llama2">llama2 (預設)</option>';
        }
    } catch (error) {
        console.error('Failed to fetch Ollama models:', error);
        modelSelect.innerHTML = '<option value="llama2">無法載入 (預設 llama2)</option>';
    }
}

function toggleModelInput() {
    const provider = document.getElementById('llm-provider').value;
    const selectContainer = document.getElementById('model-select-container');
    const customInput = document.getElementById('llm-model-custom');

    if (provider === 'ollama') {
        selectContainer.classList.remove('hidden');
        customInput.classList.add('hidden');
    } else {
        selectContainer.classList.add('hidden');
        customInput.classList.remove('hidden');
    }
}

async function loadRAGStats() {
    try {
        const stats = await apiGet('/rag/stats');
        document.getElementById('rag-status').textContent =
            `📊 向量數: ${stats.total_vectors} | 文件: ${stats.total_documents}`;
    } catch (error) {
        document.getElementById('rag-status').textContent = '📊 向量數: -';
        console.error('Failed to load RAG stats:', error);
    }
}

async function indexAllForRAG() {
    if (!confirm('確定要建立所有書籍的向量索引？這可能需要一段時間。')) {
        return;
    }

    const statusEl = document.getElementById('rag-status');
    statusEl.textContent = '📊 正在建立索引...';

    try {
        const result = await apiPost('/rag/index-all', {});
        alert(`索引完成！\n書籍: ${result.books_indexed}\n向量塊: ${result.chunks_indexed}`);
        loadRAGStats();
    } catch (error) {
        alert('索引失敗: ' + error.message);
        loadRAGStats();
    }
}

async function askAI() {
    const question = document.getElementById('ai-question').value.trim();

    if (!question) {
        alert('請輸入問題');
        return;
    }

    const provider = document.getElementById('llm-provider').value;
    const model = provider === 'ollama'
        ? document.getElementById('llm-model').value
        : document.getElementById('llm-model-custom').value;
    const searchMode = document.getElementById('search-mode').value;
    const customPrompt = document.getElementById('custom-prompt').value.trim();

    const responseEl = document.getElementById('ai-response');
    const sourcesEl = document.getElementById('ai-sources');

    responseEl.innerHTML = '<div class="loading"></div><p style="text-align:center;">AI 正在分析中...</p>';
    sourcesEl.classList.add('hidden');

    try {
        const result = await apiPost('/rag/ask', {
            question: question,
            llm_provider: provider,
            model: model,
            top_k: 5,
            search_mode: searchMode,
            custom_prompt: customPrompt || null
        });

        // 顯示回答
        responseEl.innerHTML = `
            <div class="ai-answer">
                <h4>🤖 AI 回答</h4>
                <div class="answer-content">${result.answer.replace(/\n/g, '<br>')}</div>
            </div>
        `;

        // 顯示來源
        if (result.sources && result.sources.length > 0) {
            sourcesEl.classList.remove('hidden');
            document.getElementById('source-list').innerHTML = result.sources.map(src => `
                <div class="source-item" onclick="openPreviewModal('${src.book_id}', '${src.book_title.replace(/'/g, "\\'")}', ${src.page_number})">
                    <span class="source-title">${src.book_title}</span>
                    <span class="source-page">第 ${src.page_number} 頁</span>
                </div>
            `).join('');
        }
    } catch (error) {
        responseEl.innerHTML = `
            <div class="error-message">
                <p>⚠️ 詢問失敗</p>
                <p style="font-size: 0.875rem;">${error.message}</p>
            </div>
        `;
    }
}

function updatePromptTemplate() {
    const template = document.getElementById('prompt-template').value;
    const container = document.getElementById('custom-prompt-container');
    const textarea = document.getElementById('custom-prompt');

    const templates = {
        'general': '', // 使用後端預設
        'fact-check': `你是一位極其嚴謹的建築史與技術專家。請根據提供的書籍內容，精確回答問題。
注意事項：
1. 必須核對建築師名稱、建造日期、具體數據。
2. 如果書籍內容中提到多個類似項目，請明確區分。
3. 如果資訊不完整，請說明「根據現有資料僅能得知...」。
4. 保持專業、簡潔且客觀。

內容：
{context}

問題：{question}`,
        'summary': `請針對提供的書籍內容進行要點總結。
要求：
1. 使用條列式 (Bullet Points)。
2. 提取核心設計理念或關鍵數據。
3. 總結不超過 300 字。

內容：
{context}

問題：{question}`,
        'custom': textarea.value // 保留原本輸入
    };

    if (template === 'custom') {
        container.classList.remove('hidden');
    } else {
        container.classList.add('hidden');
        textarea.value = templates[template] || '';
    }
}

// ============================================================
// PDF Preview
// ============================================================

let currentPreviewBookId = null;
let currentPreviewPage = 1;
let currentPreviewTitle = "";

function openPreviewModal(bookId, title, pageNumber) {
    currentPreviewBookId = bookId;
    currentPreviewPage = parseInt(pageNumber);
    currentPreviewTitle = title;

    const modal = document.getElementById('preview-modal');
    renderPreviewImage();
    modal.classList.add('active');
}

function renderPreviewImage() {
    const img = document.getElementById('preview-image');
    const loading = document.getElementById('preview-loading');
    const titleEl = document.getElementById('preview-title');
    const infoEl = document.getElementById('preview-info');
    const indicatorEl = document.getElementById('preview-page-indicator');

    titleEl.textContent = currentPreviewTitle;
    infoEl.textContent = `來自 PDF 檔案`;
    indicatorEl.textContent = `第 ${currentPreviewPage} 頁`;

    // Reset modal state
    img.style.display = 'none';
    loading.style.display = 'block';

    // Load preview image
    img.src = `/api/books/${currentPreviewBookId}/preview/${currentPreviewPage}?t=${Date.now()}`;

    img.onload = () => {
        loading.style.display = 'none';
        img.style.display = 'inline-block';
    };

    img.onerror = () => {
        loading.style.display = 'none';
        alert('預覽頁面載入失敗。這可能是因為已到達文件末尾。');
    };
}

function prevPreviewPage() {
    if (currentPreviewPage > 1) {
        currentPreviewPage--;
        renderPreviewImage();
    }
}

function nextPreviewPage() {
    currentPreviewPage++;
    renderPreviewImage();
}

function closePreviewModal() {
    document.getElementById('preview-modal').classList.remove('active');
    document.getElementById('preview-image').src = '';
    currentPreviewBookId = null;
}

async function openLocalFileInPreview() {
    if (!currentPreviewBookId) return;
    await openLocalFile(currentPreviewBookId, currentPreviewPage);
}

async function openLocalFile(bookId, page = 1) {
    try {
        const result = await apiPost(`/books/${bookId}/open`, {
            page_number: page
        });
        console.log('File opened:', result.message);
    } catch (error) {
        alert('無法開啟本地檔案: ' + error.message);
    }
}

// ============================================================
// System Control
// ============================================================

async function reloadConfig() {
    try {
        const btn = event.target;
        btn.disabled = true;
        btn.innerText = '🌀 重載中...';

        const result = await apiPost('/api/system/reload', {});
        alert(`✅ ${result.message}\n成功重載: ${result.reloaded.join(', ')}`);

        btn.disabled = false;
        btn.innerText = '🔄 重新載入配置';
        updateSystemStatus();
    } catch (error) {
        alert('❌ 重載失敗: ' + error.message);
    }
}

async function updateSystemStatus() {
    try {
        const status = await apiGet('/api/system/status');

        const backendEl = document.getElementById('status-backend');
        const meiliEl = document.getElementById('status-meili');

        if (backendEl) {
            backendEl.innerText = '執行中';
            backendEl.className = 'status-badge success';
        }

        if (meiliEl) {
            meiliEl.innerText = status.meilisearch === 'running' ? '執行中' : '未啟動';
            meiliEl.className = `status-badge ${status.meilisearch === 'running' ? 'success' : 'danger'}`;
        }
    } catch (error) {
        console.error('Failed to get system status');
    }
}

// 舊的 reloadRules 改名為 reloadConfig
function reloadRules() {
    reloadConfig();
}

// ============================================================
// Initialize
// ============================================================

document.addEventListener('DOMContentLoaded', () => {
    loadStats();
});
