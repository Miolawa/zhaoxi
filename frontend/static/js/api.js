// 与本地 Flask 服务通信。所有请求同源，不访问任何外部地址。
export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function parseResponse(response) {
  let payload = null;
  const text = await response.text();
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }
  if (!response.ok) {
    const message =
      (payload && (payload.error || payload.message)) ||
      (response.status === 413 ? "文件太大了，请压缩后再试" : `请求失败（${response.status}）`);
    throw new ApiError(message, response.status);
  }
  return payload || {};
}

async function request(method, path, body) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    if (body instanceof FormData) {
      options.body = body;
    } else {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new ApiError("连接不到朝夕的本地服务，请确认应用仍在运行后重试", 0);
  }
  return parseResponse(response);
}

export const api = {
  get(path) {
    return request("GET", path);
  },
  post(path, body = {}) {
    return request("POST", path, body);
  },
  put(path, body = {}) {
    return request("PUT", path, body);
  },
  del(path) {
    return request("DELETE", path);
  },
  upload(path, file, field = "file") {
    const form = new FormData();
    form.append(field, file, file.name || "upload");
    return request("POST", path, form);
  },
};
