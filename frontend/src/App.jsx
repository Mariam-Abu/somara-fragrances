
import React, { useEffect, useMemo, useState } from "react";
import {
  ArrowDown, ArrowRight, Menu, X, ShoppingBag, Sparkles,
  Plus, Minus, Trash2, Package, LogOut, RefreshCw, ShieldCheck, Search, Truck,
  Instagram, Ghost, Music2
} from "lucide-react";
import { apiRequest, money, getApiBase } from "./api";
const SHOWCASE_PRODUCTS = [
  {
    id: 2,
    name: "ASE",
    slug: "ase",
    top_notes: "Bergamot, citrus, ginger",
    heart_notes: "Black tea, aromatic spices, cinnamon",
    base_notes: "Amber, vanilla, tobacco, musk, woods",
    size_ml: 50,
    price_ngn: "29000.00",
    price_10ml_ngn: "10000.00",
    stock_quantity: 0,
    stock_10ml_quantity: 0,
    available_quantity: 0,
    available_10ml_quantity: 0,
    image_url: "/images/ase-product.jpeg",
    is_active: true,
  },
  {
    id: 3,
    name: "AMANI",
    slug: "amani",
    top_notes: "Pineapple, bergamot, blackcurrant, citrus",
    heart_notes: "Aromatic spices, warm fruity accords",
    base_notes: "Vanilla, oud, cedar wood, amber, musk",
    size_ml: 50,
    price_ngn: "29000.00",
    price_10ml_ngn: "10000.00",
    stock_quantity: 0,
    stock_10ml_quantity: 0,
    available_quantity: 0,
    available_10ml_quantity: 0,
    image_url: "/images/amani-product.jpeg",
    is_active: true,
  },
  {
    id: 4,
    name: "IFÉ",
    slug: "ife",
    top_notes: "Cherry, bitter almond, fruity sweetness, bright florals",
    heart_notes: "Tuberose, jasmine, rose, rich floral accords",
    base_notes: "Oud, amber, vanilla, musk, warm woods",
    size_ml: 50,
    price_ngn: "29000.00",
    price_10ml_ngn: "10000.00",
    stock_quantity: 0,
    stock_10ml_quantity: 0,
    available_quantity: 0,
    available_10ml_quantity: 0,
    image_url: "/images/ife-product.jpeg",
    is_active: true,
  },
  {
    id: 5,
    name: "ZINA",
    slug: "zina",
    top_notes: "Soft peach, delicate fruity notes, fresh florals",
    heart_notes: "Rose, jasmine, tuberose, powdery musk",
    base_notes: "Musk, amber, oud, vanilla, soft woods",
    size_ml: 50,
    price_ngn: "29000.00",
    price_10ml_ngn: "10000.00",
    stock_quantity: 0,
    stock_10ml_quantity: 0,
    available_quantity: 0,
    available_10ml_quantity: 0,
    image_url: "/images/zina-product.jpeg",
    is_active: true,
  },
];
const I = "/images/";

const campaign = {
  ASE: { image: "ase-product.jpeg", color: "#171717" },
  AMANI: { image: "amani-product.jpeg", color: "#174d4b" },
  "IFÉ": { image: "ife-product.jpeg", color: "#76252b" },
  ZINA: { image: "zina-product.jpeg", color: "#eabdc8" },
};

const noteArtwork = {
  ASE: "ase-fragrance-notes.jpeg",
  AMANI: "amani-fragrance-notes.jpeg",
  "IFÉ": "ife-fragrance-notes.jpeg",
  ZINA: "zina-fragrance-notes.jpeg",
};

const emptyProduct = {
  name: "", slug: "", category: "", description: "", top_notes: "", heart_notes: "",
  base_notes: "", fragrance_family: "", intensity: "", occasions: "",
  size_ml: 50, price_ngn: "", stock_quantity: 0, price_10ml_ngn: "",
  stock_10ml_quantity: 0, image_url: "", is_active: true,
};

function productImage(product) {
  if (product.image_url) {
    return product.image_url.startsWith("/uploads/")
      ? `${getApiBase()}${product.image_url}`
      : product.image_url;
  }
  const known = campaign[String(product.name || "").toUpperCase()];
  if (known) return `${I}${known.image}`;
  return `${I}somara-collection-approved.jpeg`;
}

function availableQuantity(product) {
  return Number(product.available_quantity ?? product.stock_quantity ?? 0);
}
function sizeOption(product, sizeMl) {
  if (Number(sizeMl) === 10 && product.price_10ml_ngn != null) {
    return {
      size_ml: 10,
      price_ngn: Number(product.price_10ml_ngn),
      available_quantity: Number(product.available_10ml_quantity ?? product.stock_10ml_quantity ?? 0),
    };
  }
  if (Number(sizeMl) === Number(product.size_ml)) {
    return {
      size_ml: Number(product.size_ml),
      price_ngn: Number(product.price_ngn),
      available_quantity: availableQuantity(product),
    };
  }
  return null;
}
function sizeOptions(product) {
  return [
    ...(product.price_10ml_ngn != null ? [sizeOption(product, 10)] : []),
    sizeOption(product, product.size_ml),
  ].filter(Boolean);
}
function productMood(product) {
  return product.fragrance_family || product.category || "THE PRESENCE COLLECTION";
}
function errorMessage(error) {
  return error?.message || "Something went wrong. Please try again.";
}

function customerOrderStatus(status) {
  return ({
    pending: "Order placed",
    confirmed: "Order confirmed",
    processing: "Processing",
    dispatched: "Shipped / Dispatched",
    delivered: "Delivered",
    cancelled: "Cancelled",
  })[status] || status;
}

function readOrderConfirmation() {
  try {
    const saved = JSON.parse(sessionStorage.getItem("somara_order_confirmation") || "null");
    return saved && typeof saved === "object" ? saved : null;
  } catch (error) {
    if (error instanceof SyntaxError) {
      sessionStorage.removeItem("somara_order_confirmation");
      return null;
    }
    throw error;
  }
}

function selectedDeliveryZone(zones, state, city) {
  const stateZones = zones.filter(zone => zone.is_active && zone.state === state);
  return stateZones.find(zone => zone.city && zone.city === city)
    || stateZones.find(zone => !zone.city)
    || null;
}

function App() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [heroSlide, setHeroSlide] = useState(0);
  const heroSlides = [
    { image: "somara-collection-approved.jpeg", eyebrow: "THE PRESENCE COLLECTION", title: <>Scents that<br /><em>Speak.</em></>, copy: "Four distinctive expressions. One signature world of fragrance." },
    { image: "ase-product.jpeg", eyebrow: "ASE · BOLD & GROUNDED", title: <>Make your<br /><em>presence known.</em></>, copy: "Discover a fragrance with depth, warmth and character." },
    { image: "amani-product.jpeg", eyebrow: "AMANI · FRESH & ASSURED", title: <>A fresh kind<br /><em>of confidence.</em></>, copy: "Explore the expressive world of Somara." },
    { image: "ife-product.jpeg", eyebrow: "IFÉ · EXQUISITE & MAGNETIC", title: <>Leave a little<br /><em> wonder.</em></>, copy: "Find the scent that speaks to your presence." },
    { image: "zina-product.jpeg", eyebrow: "ZINA · SOFT & GRACEFUL", title: <>Quietly<br /><em>unforgettable.</em></>, copy: "Discover softness, elegance and a signature all your own." },
  ];
  const [products, setProducts] = useState([]);
  const [productsLoading, setProductsLoading] = useState(true);
  const [productsError, setProductsError] = useState("");
  const [showcaseMode, setShowcaseMode] = useState(false); const [selected, setSelected] = useState(null);
  const [selectedSize, setSelectedSize] = useState(50);
  const [cartHydrated, setCartHydrated] = useState(false);
  const [cart, setCart] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("somara_cart") || "[]");
      return Array.isArray(saved) ? saved.flatMap(item => {
        const id = Number(item?.id ?? item?.product_id);
        const selectedSizeMl = Number(item?.selected_size_ml ?? item?.size_ml);
        const quantity = Number(item?.quantity);
        return Number.isInteger(id) && id > 0
          && Number.isInteger(selectedSizeMl) && selectedSizeMl > 0
          && Number.isInteger(quantity) && quantity > 0
          ? [{ ...item, id, selected_size_ml: selectedSizeMl, quantity }]
          : [];
      }) : [];
    } catch (error) {
      if (error instanceof SyntaxError) {
        localStorage.removeItem("somara_cart");
        return [];
      }
      throw error;
    }
  });
  const [panel, setPanel] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [checkout, setCheckout] = useState({
    customer_name: "", customer_email: "", customer_phone: "",
    delivery_state: "", delivery_city: "", delivery_address: "",
  });
  const [orderReference, setOrderReference] = useState("");
  const [paymentReference, setPaymentReference] = useState("");
  const [trackingReference, setTrackingReference] = useState("");
  const [trackingEmail, setTrackingEmail] = useState("");
  const [trackingResult, setTrackingResult] = useState(null);
  const [trackingError, setTrackingError] = useState("");
  const [confirmationOrder, setConfirmationOrder] = useState(readOrderConfirmation);
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPassword, setAdminPassword] = useState("");
  const [token, setToken] = useState(() => sessionStorage.getItem("somara_admin_token") || "");
  const [adminProducts, setAdminProducts] = useState([]);
  const [adminOrders, setAdminOrders] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [stockMovements, setStockMovements] = useState([]);
  const [adminReports, setAdminReports] = useState(null);
  const [productForm, setProductForm] = useState(emptyProduct);
  const [editingId, setEditingId] = useState(null);
  const [adminTab, setAdminTab] = useState("products");
  const [productSearch, setProductSearch] = useState("");
  const [familyFilter, setFamilyFilter] = useState("");
  const [productSort, setProductSort] = useState("newest");
  const [deliveryZones, setDeliveryZones] = useState([]);
  const [newsletterEmail, setNewsletterEmail] = useState("");
  const [newsletterNotice, setNewsletterNotice] = useState("");
  const [newsletterNoticeError, setNewsletterNoticeError] = useState(false);
  const [newsletterConsent, setNewsletterConsent] = useState(false);
  const [newsletterUnsubscribeMode, setNewsletterUnsubscribeMode] = useState(false);
  const [quizAnswers, setQuizAnswers] = useState([null, null, null, null, null]);
  const [quizStep, setQuizStep] = useState(0);
  const [quizResults, setQuizResults] = useState([]);
  const [quizOpen, setQuizOpen] = useState(false);
  const [paymentStatus, setPaymentStatus] = useState("");
  const [checkoutQuote, setCheckoutQuote] = useState(null);
  const [quoteError, setQuoteError] = useState("");
  const [dashboard, setDashboard] = useState(null);
  const [zoneForm, setZoneForm] = useState({ state: "", city: "", fee_ngn: "", is_active: true });
  const [editingZoneId, setEditingZoneId] = useState(null);
  const [adminSearch, setAdminSearch] = useState("");
  const [orderStatusFilter, setOrderStatusFilter] = useState("");
  const [paymentStatusFilter, setPaymentStatusFilter] = useState("");
  const [orderPage, setOrderPage] = useState(0);
  const [orderCount, setOrderCount] = useState(0);
  const [newsletterSubscribers, setNewsletterSubscribers] = useState([]);

  const cartCount = cart.reduce((sum, item) => sum + item.quantity, 0);
  const cartTotal = cart.reduce((sum, item) => sum + Number(item.selected_price_ngn ?? item.price_ngn) * item.quantity, 0);
  const cartHasUnavailableItems = cart.some(item => {
    const latest = products.find(product => product.id === item.id && product.is_active);
    const option = latest && sizeOption(latest, item.selected_size_ml);
    return !option || option.available_quantity < item.quantity;
  });
  const availableFamilies = useMemo(
    () => [...new Set(products.map(product => product.fragrance_family).filter(Boolean))].sort(),
    [products]
  );
  const activeDeliveryZones = useMemo(
    () => deliveryZones.filter(zone => zone.is_active),
    [deliveryZones]
  );
  const visibleProducts = useMemo(() => {
    const term = productSearch.trim().toLowerCase();
    const filtered = products.filter(product => {
      const searchable = [
        product.name, product.category, product.description, product.top_notes,
        product.heart_notes, product.base_notes, product.fragrance_family,
      ].filter(Boolean).join(" ").toLowerCase();
      return (!term || searchable.includes(term))
        && (!familyFilter || product.fragrance_family === familyFilter);
    });
    return filtered.sort((a, b) => {
      if (productSort === "price_asc") return productPrice(a) - productPrice(b);
      if (productSort === "price_desc") return productPrice(b) - productPrice(a);
      if (productSort === "name") return a.name.localeCompare(b.name);
      return new Date(b.created_at || 0) - new Date(a.created_at || 0);
    });
  }, [products, productSearch, familyFilter, productSort]);
  const checkoutZone = selectedDeliveryZone(deliveryZones, checkout.delivery_state, checkout.delivery_city);
  const checkoutTotal = Number(checkoutQuote?.total_ngn ?? (cartTotal + Number(checkoutZone?.fee_ngn || 0)));

  useEffect(() => {
    if (!cartHydrated) return;
    localStorage.setItem("somara_cart", JSON.stringify(cart.map(item => ({
      product_id: item.id,
      size_ml: item.selected_size_ml,
      quantity: item.quantity,
    }))));
  }, [cart, cartHydrated]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setHeroSlide(current => (current + 1) % heroSlides.length);
    }, 5500);
    return () => window.clearInterval(timer);
  }, [heroSlides.length]);

  useEffect(() => {
    apiRequest("/api/orders/delivery-zones")
      .then(data => setDeliveryZones(Array.isArray(data) ? data : []))
      .catch(error => setNotice(errorMessage(error)));
  }, []);

  useEffect(() => {
    if (panel !== "checkout" || !checkout.delivery_state || !cart.length) {
      setCheckoutQuote(null);
      setQuoteError("");
      return;
    }
    let active = true;
    setCheckoutQuote(null);
    setQuoteError("");
    apiRequest("/api/orders/quote", {
      method: "POST",
      body: JSON.stringify({
        delivery_state: checkout.delivery_state,
        delivery_city: checkout.delivery_city || null,
        items: cart.map(item => ({
          product_id: item.id,
          size_ml: item.selected_size_ml,
          quantity: item.quantity,
        })),
      }),
    }).then(quote => {
      if (active) setCheckoutQuote(quote);
    }).catch(error => {
      if (active) setQuoteError(errorMessage(error));
    });
    return () => { active = false; };
  }, [panel, checkout.delivery_state, checkout.delivery_city, cart]);

  async function loadProducts() {
    setProductsLoading(true);
    setProductsError("");
    try {
      const data = await apiRequest("/api/products");
      const currentProducts = Array.isArray(data) ? data : [];
      setProducts(currentProducts);
      let removedCount = 0;
      let adjustedCount = 0;
      const currentCart = cart.flatMap(item => {
        const latest = currentProducts.find(product => product.id === item.id && product.is_active);
        if (!latest) {
          removedCount += 1;
          return [];
        }
        const option = sizeOption(latest, item.selected_size_ml);
        if (!option || option.available_quantity < 1) {
          removedCount += 1;
          return [];
        }
        if (item.quantity > option.available_quantity) adjustedCount += 1;
        return [{
          ...latest,
          quantity: Math.min(item.quantity, option.available_quantity),
          selected_size_ml: item.selected_size_ml,
          selected_price_ngn: option.price_ngn,
        }];
      });
      setCart(currentCart);
      setCartHydrated(true);
      if (removedCount || adjustedCount) {
        setNotice("Your bag was refreshed against current availability. Unavailable items were removed and quantities were adjusted.");
      }
    } catch (error) {
      if (error instanceof TypeError) {
        // Use the verified product catalogue when the live API is unreachable.
        setProducts(SHOWCASE_PRODUCTS);
        setProductsError("");
        setShowcaseMode(true);

        // Do not retain old cart items in the temporary showcase.
        setCart([]);
        setCartHydrated(true);

        setNotice(
          "You're viewing the Somara Fragrances preview. Online ordering and payments are not yet available."
        );
      } else {
        setProductsError(errorMessage(error));
        setCartHydrated(true);
      }
    } finally {
      setProductsLoading(false);
    }
  }

  useEffect(() => { loadProducts(); }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (window.location.pathname === "/order-confirmation") {
      const savedOrder = readOrderConfirmation();
      if (savedOrder) {
        setConfirmationOrder(savedOrder);
        setOrderReference(savedOrder.reference || "");
        setPaymentStatus(savedOrder.payment_status || "unpaid");
        setPanel("order-success");
      }
    }
    if (window.location.pathname !== "/payment/callback") return;
    const reference = params.get("reference")
      || params.get("trxref")
      || sessionStorage.getItem("somara_pending_payment_reference")
      || sessionStorage.getItem("somara_last_payment_reference");
    if (!reference) {
      setPaymentStatus("verification_error");
      setPanel("order-success");
      setNotice("The payment return did not include a transaction reference. Your payment has not been marked as confirmed.");
      return;
    }
    setPaymentReference(reference);
    sessionStorage.setItem("somara_last_payment_reference", reference);
    setPaymentStatus("verifying");
    setOrderReference(sessionStorage.getItem("somara_pending_order_reference") || "");
    setPanel("order-success");
    verifyPayment(reference);
  }, []);

  async function verifyPayment(reference) {
    setBusy(true);
    try {
      const result = await apiRequest(`/api/payments/verify/${encodeURIComponent(reference)}`);
      setPaymentStatus(result.payment_status);
      setOrderReference(result.reference);
      setPanel("order-success");
      if (confirmationOrder) {
        const updated = { ...confirmationOrder, payment_status: result.payment_status };
        setConfirmationOrder(updated);
        sessionStorage.setItem("somara_order_confirmation", JSON.stringify(updated));
      }
      const messages = {
        paid: "Payment confirmed. Thank you for your order.",
        paid_review: "Payment was verified and is awaiting a fulfillment review.",
        failed: "Payment was unsuccessful. Your stock reservation has been released.",
        expired: "This payment reservation expired. Please place a new order.",
      };
      setNotice(messages[result.payment_status] || "Payment status updated. You can track your order with its reference.");
      sessionStorage.setItem("somara_last_payment_reference", reference);
      if (result.payment_status !== "unpaid") {
        sessionStorage.removeItem("somara_pending_order_reference");
        sessionStorage.removeItem("somara_pending_payment_reference");
      }
      const params = new URLSearchParams(window.location.search);
      params.delete("reference");
      params.delete("trxref");
      const query = params.toString();
      window.history.replaceState({}, "", `/order-confirmation${query ? `?${query}` : ""}${window.location.hash}`);
    } catch (error) {
      const pendingOrder = sessionStorage.getItem("somara_pending_order_reference");
      if (pendingOrder) setOrderReference(pendingOrder);
      setPaymentStatus("verification_error");
      setPanel("order-success");
      setNotice(`Payment could not be verified yet. Do not place another order; try verification again. ${errorMessage(error)}`);
    } finally {
      setBusy(false);
    }
  }

  const goTo = (id) => {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
    setMenuOpen(false);
  };

  function openProduct(product) {
    setSelected(product);
    setSelectedSize(Number(product.size_ml) === 50 ? 50 : Number(product.size_ml));
  }

  function addToCart(product, sizeMl = product.size_ml) {
    const option = sizeOption(product, sizeMl);
    if (!option || option.available_quantity < 1) {
      setNotice("This fragrance is currently out of stock.");
      return;
    }
    setCart(current => {
      const found = current.find(item => item.id === product.id && item.selected_size_ml === option.size_ml);
      if (found) {
        return current.map(item => item.id === product.id
          && item.selected_size_ml === option.size_ml
          ? { ...item, quantity: Math.min(item.quantity + 1, option.available_quantity) }
          : item);
      }
      return [...current, {
        ...product,
        selected_size_ml: option.size_ml,
        selected_price_ngn: option.price_ngn,
        quantity: 1,
      }];
    });
    setSelected(null);
    setPanel("cart");
  }

  function changeQuantity(productId, sizeMl, delta) {
    setCart(current => current
      .map(item => item.id === productId
        && item.selected_size_ml === sizeMl
        ? { ...item, quantity: Math.min(sizeOption(item, sizeMl)?.available_quantity ?? 0, item.quantity + delta) }
        : item)
      .filter(item => item.quantity > 0));
  }

  async function submitOrder(event) {
    event.preventDefault();
    if (
      showcaseMode ||
      busy ||
      !cart.length ||
      productsLoading ||
      productsError ||
      cartHasUnavailableItems
    ) {
      if (showcaseMode) {
        setNotice("Online ordering will be available when the Somara store is fully connected.");
      }
      return;
    }
    setBusy(true);
    try {
      const order = await apiRequest("/api/orders", {
        method: "POST",
        body: JSON.stringify({
          ...checkout,
          items: cart.map(item => ({
            product_id: item.id,
            size_ml: item.selected_size_ml,
            quantity: item.quantity,
          })),
        }),
      });
      setOrderReference(order.reference);
      sessionStorage.setItem("somara_pending_order_reference", order.reference);
      setPaymentStatus("unpaid");
      const summary = {
        reference: order.reference,
        items: order.items || [],
        subtotal_ngn: order.subtotal_ngn,
        delivery_fee_ngn: order.delivery_fee_ngn,
        total_ngn: order.total_ngn,
        payment_status: order.payment_status,
        order_status: order.order_status,
        created_at: order.created_at,
      };
      setConfirmationOrder(summary);
      sessionStorage.setItem("somara_order_confirmation", JSON.stringify(summary));
      window.history.pushState({}, "", "/order-confirmation");
      setCart([]);
      setPanel("order-success");
      await loadProducts();
      try {
        const payment = await apiRequest(`/api/orders/${encodeURIComponent(order.reference)}/payment`, {
          method: "POST",
        });
        setPaymentReference(payment.reference);
        sessionStorage.setItem("somara_pending_payment_reference", payment.reference);
        window.location.assign(payment.authorization_url);
      } catch (paymentError) {
        setNotice(`Order created, but payment could not start: ${errorMessage(paymentError)}`);
      }
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function trackOrder(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setTrackingResult(null);
    setTrackingError("");
    try {
      const result = await apiRequest("/api/orders/track", {
        method: "POST",
        body: JSON.stringify({
          reference: trackingReference.trim(),
          email: trackingEmail.trim(),
        }),
      });
      setTrackingResult(result);
    } catch (error) {
      setTrackingError(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function startPayment() {
    if (!orderReference) return;
    setBusy(true);
    try {
      const payment = await apiRequest(`/api/orders/${encodeURIComponent(orderReference)}/payment`, {
        method: "POST",
      });
      setPaymentReference(payment.reference);
      sessionStorage.setItem("somara_pending_order_reference", orderReference);
      sessionStorage.setItem("somara_pending_payment_reference", payment.reference);
      window.location.assign(payment.authorization_url);
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function submitNewsletter(event) {
    event.preventDefault();
    setNewsletterNotice("");
    setNewsletterNoticeError(false);
    const website = event.currentTarget.elements.website.value;
    try {
      const result = await apiRequest(
        newsletterUnsubscribeMode ? "/api/newsletter/unsubscribe" : "/api/newsletter/subscribe",
        {
          method: "POST",
          body: JSON.stringify(newsletterUnsubscribeMode
            ? { email: newsletterEmail }
            : { email: newsletterEmail, consent: newsletterConsent, website }),
        }
      );
      setNewsletterNotice(result.message);
      setNewsletterEmail("");
      setNewsletterConsent(false);
    } catch (error) {
      setNewsletterNotice(errorMessage(error));
      setNewsletterNoticeError(true);
    }
  }

  function submitQuiz(event) {
    event.preventDefault();
    if (quizAnswers.some(answer => answer === null)) return;
    const scores = { "IFÉ": 0, ZINA: 0, AMANI: 0, ASE: 0 };
    const outcomes = ["IFÉ", "ZINA", "AMANI", "ASE"];
    quizAnswers.forEach(answer => { scores[outcomes[answer]] += 1; });
    const highest = Math.max(...Object.values(scores));
    const descriptions = {
      "IFÉ": "Sensual, exquisite and magnetic.",
      ZINA: "Soft, graceful and intimate.",
      AMANI: "Fresh, sophisticated and assured.",
      ASE: "Bold, grounded and regal.",
    };
    const images = {
      "IFÉ": "ife-product.jpeg", ZINA: "zina-product.jpeg",
      AMANI: "amani-product.jpeg", ASE: "ase-product.jpeg",
    };
    const winners = Object.entries(scores)
      .filter(([, score]) => score === highest)
      .map(([name, score]) => {
        const product = products.find(item => String(item.name || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase() === name.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase());
        return { name, score, description: descriptions[name], image: images[name], product };
      });
    setQuizResults(winners);
  }

  function resetQuiz() {
    setQuizAnswers([null, null, null, null, null]);
    setQuizStep(0);
    setQuizResults([]);
  }

  async function adminLogin(event) {
    event.preventDefault();
    setBusy(true);
    try {
      const body = new URLSearchParams();
      body.set("username", adminEmail);
      body.set("password", adminPassword);
      const result = await apiRequest("/api/auth/login", {
        method: "POST",
        body,
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
      });
      sessionStorage.setItem("somara_admin_token", result.access_token);
      setToken(result.access_token);
      setAdminPassword("");
      setNotice("Admin login successful.");
      await loadAdminData(result.access_token);
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function adminRequest(path, options = {}, authToken = token) {
    return apiRequest(path, {
      ...options,
      headers: { ...(options.headers || {}), Authorization: `Bearer ${authToken}` },
    });
  }

  async function loadAdminData(authToken = token) {
    if (!authToken) return;
    setBusy(true);
    try {
      const [p, o, orderTotal, summary, zones, subscribers, stock, movements, reports] = await Promise.all([
        adminRequest("/api/admin/products", {}, authToken),
        adminRequest("/api/admin/orders?limit=100&offset=0", {}, authToken),
        adminRequest("/api/admin/orders/count", {}, authToken),
        adminRequest("/api/admin/dashboard", {}, authToken),
        adminRequest("/api/admin/delivery-zones", {}, authToken),
        adminRequest("/api/admin/newsletter-subscribers", {}, authToken),
        adminRequest("/api/admin/inventory", {}, authToken),
        adminRequest("/api/admin/inventory/movements", {}, authToken),
        adminRequest("/api/admin/reports", {}, authToken),
      ]);
      setAdminProducts(p);
      setAdminOrders(o);
      setOrderCount(orderTotal.total);
      setOrderPage(0);
      setDashboard(summary);
      setDeliveryZones(zones);
      setNewsletterSubscribers(subscribers);
      setInventory(stock);
      setStockMovements(movements);
      setAdminReports(reports);
    } catch (error) {
      if (error.status === 401) {
        sessionStorage.removeItem("somara_admin_token");
        setToken("");
      }
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function loadAdminOrders(
    page = 0,
    search = adminSearch,
    orderStatus = orderStatusFilter,
    paymentStatus = paymentStatusFilter,
  ) {
    const query = new URLSearchParams({ limit: "100", offset: String(page * 100) });
    if (search.trim()) query.set("search", search.trim());
    if (orderStatus) query.set("order_status", orderStatus);
    if (paymentStatus) query.set("payment_status", paymentStatus);
    setBusy(true);
    try {
      const [orders, count] = await Promise.all([
        adminRequest(`/api/admin/orders?${query}`),
        adminRequest(`/api/admin/orders/count?${query}`),
      ]);
      setAdminOrders(orders);
      setOrderCount(count.total);
      setOrderPage(page);
    } catch (error) {
      if (error.status === 401) {
        sessionStorage.removeItem("somara_admin_token");
        setToken("");
      }
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  function logoutAdmin() {
    sessionStorage.removeItem("somara_admin_token");
    setToken("");
    setAdminProducts([]);
    setAdminOrders([]);
    setInventory([]);
    setStockMovements([]);
    setAdminReports(null);
    setNotice("You have been logged out.");
  }

  async function saveAdminProduct(event) {
    event.preventDefault();
    setBusy(true);
    try {
      const payload = {
        ...productForm,
        size_ml: Number(productForm.size_ml),
        price_ngn: Number(productForm.price_ngn),
        stock_quantity: Number(productForm.stock_quantity),
        price_10ml_ngn: productForm.price_10ml_ngn ? Number(productForm.price_10ml_ngn) : null,
        stock_10ml_quantity: Number(productForm.stock_10ml_quantity),
        stock_change_reason: productForm.stock_change_reason || null,
      };
      await adminRequest(
        editingId ? `/api/admin/products/${editingId}` : "/api/admin/products",
        { method: editingId ? "PATCH" : "POST", body: JSON.stringify(payload) }
      );
      setProductForm(emptyProduct);
      setEditingId(null);
      await loadAdminData();
      await loadProducts();
      setNotice(editingId ? "Product updated." : "Product created.");
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function uploadProductImage(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    setBusy(true);
    try {
      const result = await adminRequest("/api/admin/uploads/products", { method: "POST", body });
      setProductForm(value => ({ ...value, image_url: result.image_url }));
      setNotice("Product image uploaded.");
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  }

  async function createDeliveryZone(event) {
    event.preventDefault();
    setBusy(true);
    try {
      await adminRequest(editingZoneId
        ? `/api/admin/delivery-zones/${editingZoneId}`
        : "/api/admin/delivery-zones", {
        method: editingZoneId ? "PATCH" : "POST",
        body: JSON.stringify({
          ...zoneForm,
          city: zoneForm.city.trim() || null,
          fee_ngn: zoneForm.fee_ngn,
        }),
      });
      setZoneForm({ state: "", city: "", fee_ngn: "", is_active: true });
      setEditingZoneId(null);
      await loadAdminData();
      setNotice("Delivery zone saved.");
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function toggleDeliveryZone(zone) {
    setBusy(true);
    try {
      await adminRequest(`/api/admin/delivery-zones/${zone.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !zone.is_active }),
      });
      await loadAdminData();
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  function editDeliveryZone(zone) {
    setEditingZoneId(zone.id);
    setZoneForm({
      state: zone.state,
      city: zone.city || "",
      fee_ngn: zone.fee_ngn,
      is_active: zone.is_active,
    });
  }

  async function toggleNewsletterSubscriber(subscriber) {
    setBusy(true);
    try {
      await adminRequest(`/api/admin/newsletter-subscribers/${subscriber.id}?is_active=${!subscriber.is_active}`, {
        method: "PATCH",
      });
      await loadAdminData();
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function exportNewsletterSubscribers() {
    try {
      const csv = await adminRequest("/api/admin/newsletter-subscribers/export.csv");
      const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = "somara-newsletter-subscribers.csv";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setNotice(errorMessage(error));
    }
  }

  function startEdit(product) {
    setEditingId(product.id);
    setProductForm({
      name: product.name || "", slug: product.slug || "", category: product.category || "",
      description: product.description || "", top_notes: product.top_notes || "",
      heart_notes: product.heart_notes || "", base_notes: product.base_notes || "",
      fragrance_family: product.fragrance_family || "", intensity: product.intensity || "",
      occasions: product.occasions || "",
      size_ml: product.size_ml || 50, price_ngn: product.price_ngn || "",
      stock_quantity: product.stock_quantity || 0,
      price_10ml_ngn: product.price_10ml_ngn || "",
      stock_10ml_quantity: product.stock_10ml_quantity || 0,
      stock_change_reason: "",
      image_url: product.image_url || "",
      is_active: product.is_active,
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function deactivateProduct(product) {
    if (!window.confirm(`Deactivate ${product.name}? It will no longer appear in the public collection.`)) return;
    setBusy(true);
    try {
      await adminRequest(`/api/admin/products/${product.id}`, { method: "DELETE" });
      await loadAdminData();
      await loadProducts();
      setNotice(`${product.name} has been deactivated.`);
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function updateOrderStatus(orderId, order_status, note = "") {
    setBusy(true);
    try {
      await adminRequest(`/api/admin/orders/${orderId}/status`, {
        method: "PATCH", body: JSON.stringify({ order_status, note: note || null }),
      });
      await loadAdminData();
      setNotice("Order status updated.");
    } catch (error) {
      setNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (panel === "admin" && token) loadAdminData(token);
    // Load only when opening the admin panel or when the token changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [panel, token]);

  return <div className="site-shell">
    <div className="announcement">A WORLD OF FRAGRANCE, DELIVERED TO YOUR DOOR <span>✦</span> NATIONWIDE DELIVERY IN NIGERIA</div>
    <header className="header">
      <button className="mobile-menu icon-button" onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle menu">{menuOpen ? <X /> : <Menu />}</button>
      <a className="wordmark" href="#top" aria-label="Somara Fragrances home">
        <span>SOMARA</span><small>FRAGRANCES</small>
      </a>
      <nav className={menuOpen ? "nav nav-open" : "nav"}>
        <button onClick={() => goTo("top")}>Home</button>
        <button onClick={() => goTo("collection")}>The collection</button>
        <button onClick={() => goTo("story")}>Our world</button>
        <button onClick={() => goTo("discover")}>Find your scent</button>
      </nav>
      <button className="bag-button" onClick={() => setPanel("cart")}><ShoppingBag size={18} /><span>Bag</span><i>{cartCount}</i></button>
    </header>

    <main id="top">
      <section className="hero hero-slideshow" aria-label="Somara campaign slideshow">
        <div className="hero-slide-image-wrap">
          <img className="hero-slide-backdrop" src={`${I}${heroSlides[heroSlide].image}`} alt="" aria-hidden="true" />
          <img key={heroSlides[heroSlide].image} className="hero-slide-image" src={`${I}${heroSlides[heroSlide].image}`} alt={`${heroSlides[heroSlide].eyebrow} Somara fragrance campaign`} />
        </div>
        <div className="hero-content" aria-live="polite">
          <p className="eyebrow">{heroSlides[heroSlide].eyebrow}</p>
          <h1>{heroSlides[heroSlide].title}</h1>
          <p className="hero-copy">{heroSlides[heroSlide].copy}</p>
          <button className="button button-dark" onClick={() => goTo("collection")}>Explore the collection<ArrowRight size={16} /></button>
        </div>
        <div className="hero-controls" aria-label="Slideshow controls">
          <button type="button" aria-label="Previous slide" onClick={() => setHeroSlide(current => (current - 1 + heroSlides.length) % heroSlides.length)}><span>‹</span></button>
          <div className="hero-indicators">{heroSlides.map((slide, index) => <button key={slide.image} type="button" aria-label={`Go to slide ${index + 1}`} aria-current={heroSlide === index ? "true" : "false"} className={heroSlide === index ? "active" : ""} onClick={() => setHeroSlide(index)} />)}</div>
          <button type="button" aria-label="Next slide" onClick={() => setHeroSlide(current => (current + 1) % heroSlides.length)}><span>›</span></button>
        </div>
        <button className="hero-bottom scroll-hint" onClick={() => goTo("collection")}>SCROLL TO DISCOVER <ArrowDown size={13} /></button>
      </section>

      <section className="intro section-pad">
        <p className="eyebrow">THE SOMARA PHILOSOPHY</p>
        <h2>More than a fragrance.<br /><em>An expression of you.</em></h2>
        <p className="intro-copy">Every Somara fragrance is a scent that speaks—holding a memory, setting a mood and telling a story before a word is spoken. Explore the collection and discover a fragrance that feels unmistakably yours.</p>
        <span className="fine-line" />
      </section>

      <section className="collection section-pad" id="collection">
        <div className="section-heading">
          <div><p className="eyebrow">DISCOVER SOMARA</p><h2>The Presence <em>Collection</em></h2></div>
          <p className="section-aside">Four distinct expressions.<br />One world of fragrance.</p>
        </div>
        <div className="collection-filters">
          <label className="search-field"><Search size={16} /><input aria-label="Search fragrances" placeholder="Search fragrances or notes" value={productSearch} onChange={event => setProductSearch(event.target.value)} /></label>
          <select aria-label="Filter by fragrance family" value={familyFilter} onChange={event => setFamilyFilter(event.target.value)}>
            <option value="">All fragrance families</option>
            {availableFamilies.map(family => <option key={family} value={family}>{family}</option>)}
          </select>
          <select aria-label="Sort fragrances" value={productSort} onChange={event => setProductSort(event.target.value)}>
            <option value="newest">Newest</option><option value="price_asc">Price: low to high</option>
            <option value="price_desc">Price: high to low</option><option value="name">Name</option>
          </select>
        </div>
        {productsLoading ? <div className="api-state">Connecting to the Somara collection…</div> :
          productsError ? <div className="api-state api-error"><p>We couldn't load the live collection.</p><small>{productsError}</small><button className="text-link" onClick={loadProducts}>TRY AGAIN <RefreshCw size={14} /></button></div> :
            products.length === 0 ? <div className="api-state"><p>The Presence Collection is being prepared.</p><small>New fragrances will appear here as soon as they are added to the Somara store.</small></div> :
              visibleProducts.length === 0 ? <div className="api-state"><p>No fragrances match those filters.</p><button className="text-link" onClick={() => { setProductSearch(""); setFamilyFilter(""); }}>CLEAR FILTERS</button></div> :
                <div className="product-grid">
                  {visibleProducts.map((p, i) => <article className="product-card" key={p.id}>
                    <button className="product-image" onClick={() => openProduct(p)} aria-label={`View ${p.name}`} style={{ backgroundColor: campaign[String(p.name).toUpperCase()]?.color || "#e4dfd5" }}>
                      <img src={productImage(p)} alt={`${p.name} fragrance`} />
                      <span className="view-product">DISCOVER <ArrowRight size={14} /></span>
                      <span className="product-index">0{i + 1}</span>
                    </button>
                    <div className="product-meta"><div><h3>{p.name}</h3><p>{productMood(p)}</p></div><button className="round-arrow" onClick={() => openProduct(p)} aria-label={`Discover ${p.name}`}><ArrowRight size={17} /></button></div>
                    <p className="product-price">{sizeOptions(p).map(option =>
                      <span key={option.size_ml}>{option.size_ml} ML · {money(option.price_ngn)}</span>
                    )}</p>
                    <p className="stock-label">{sizeOptions(p).map(option =>
                      <span key={option.size_ml}>{option.size_ml} ML · {option.available_quantity > 0 ? `${option.available_quantity} AVAILABLE` : "OUT OF STOCK"}</span>
                    )}</p>
                  </article>)}
                </div>}
        <div className="collection-foot"><span>THE PRESENCE COLLECTION</span><span>{String(visibleProducts.length).padStart(2, "0")} OF {String(products.length).padStart(2, "0")} PRODUCTS</span></div>
      </section>

      <section className="feature">
        <div className="feature-image"><img src={I + "travel-sprays.jpeg"} alt="Somara fragrance travel sprays" /></div>
        <div className="feature-copy"><p className="eyebrow">FRAGRANCE, YOUR WAY</p><h2>Take your<br /><em>signature</em> with you.</h2><p>From everyday moments to the occasions you keep close, discover the Somara collection and find a scent for every chapter.</p><button className="text-link" onClick={() => goTo("collection")}>EXPLORE THE COLLECTION <ArrowRight size={16} /></button></div>
      </section>

      <section className="discovery section-pad" id="discover">

        <div className="discovery-mark"><Sparkles size={27} /></div>
        <p className="eyebrow">A SCENT THAT SPEAKS TO YOU</p>
        <h2>Not sure where to begin?</h2>
        <p>Tell us a little about the fragrance experience you love. Our fragrance discovery quiz will help guide you to a Somara scent.</p>
        <button className="button button-dark" onClick={() => { setQuizOpen(open => !open); setQuizResults([]); }}>{quizOpen ? "CLOSE QUIZ" : "TAKE THE QUIZ"} <ArrowRight size={16} /></button>
        {quizOpen && <form className="aura-quiz" onSubmit={submitQuiz}>
          {quizResults.length === 0 ? <>
            <div className="aura-progress"><span>QUESTION {quizStep + 1} OF 5</span><div><i style={{ width: `${((quizStep + 1) / 5) * 100}%` }} /></div></div>
            {[
              { question: "Pick your ideal vibe", answers: ["Sensual & Magnetic", "Soft & Graceful", "Fresh & Confident", "Bold & Regal"] },
              { question: "What's your perfect weekend?", answers: ["A Night Out", "A Cozy Day In", "An Adventure", "A Lavish Event"] },
              { question: "Choose a colour", answers: ["Burgundy", "Blush Pink", "Teal Green", "Black"] },
              { question: "Your personality in one word", answers: ["Passionate", "Elegant", "Focused", "Powerful"] },
              { question: "What do people say about you?", answers: ["You have a strong presence", "You're kind & thoughtful", "You're so focused", "You're unforgettable"] },
            ].map((item, index) => index === quizStep ? <div className="aura-question" key={item.question}>
              <p className="eyebrow">AURA CHECK</p><h3>{item.question}</h3>
              <div className="aura-options">{item.answers.map((answer, optionIndex) => <button type="button" key={answer} className={quizAnswers[index] === optionIndex ? "aura-option selected" : "aura-option"} onClick={() => setQuizAnswers(current => current.map((value, answerIndex) => answerIndex === index ? optionIndex : value))}><span>{String.fromCharCode(65 + optionIndex)}</span>{answer}</button>)}</div>
            </div> : null)}
            <div className="aura-navigation">
              <button type="button" className="text-link" disabled={quizStep === 0} onClick={() => setQuizStep(step => Math.max(0, step - 1))}>BACK</button>
              {quizStep < 4 ? <button type="button" className="button button-dark" disabled={quizAnswers[quizStep] === null} onClick={() => setQuizStep(step => Math.min(4, step + 1))}>NEXT <ArrowRight size={15} /></button> : <button className="button button-dark" type="submit" disabled={quizAnswers.some(answer => answer === null)}>REVEAL MY SCENT <Sparkles size={15} /></button>}
            </div>
          </> : <div className="aura-result-wrap">
            <p className="eyebrow">YOUR SIGNATURE SCENT</p><h3>{quizResults.length > 1 ? "Your aura has more than one side." : "A fragrance that feels like you."}</h3>
            <div className="aura-results">{quizResults.map(result => <article className="aura-result" key={result.name}><img src={`${I}${result.image}`} alt={`${result.name} perfume`} /><div><p className="eyebrow">{result.score} OF 5 MATCHES</p><h4>{result.name}</h4><p>{result.description}</p>{result.product && <button type="button" className="text-link" onClick={() => { openProduct(result.product); }}>DISCOVER {result.name} <ArrowRight size={14} /></button>}</div></article>)}</div>
            <button type="button" className="button button-dark" onClick={resetQuiz}>RETAKE THE QUIZ <RefreshCw size={15} /></button>
          </div>}
        </form>}
      </section>

      <section className="story" id="story">
        <div className="story-image"><img src={I + "somara-collection-approved.jpeg"} alt="Somara fragrance collection" /></div>
        <div className="story-copy"><p className="eyebrow">THE WORLD OF SOMARA</p><h2>Designed to be<br /><em>remembered.</em></h2><p>Somara is a celebration of individuality through fragrance. Each scent brings its own character, inviting you to make it part of your story.</p><button className="text-link" onClick={() => goTo("collection")}>MEET THE COLLECTION <ArrowRight size={16} /></button></div>
      </section>

      <section className="newsletter section-pad">
        <p className="eyebrow">STAY IN THE KNOW</p><h2>Something beautiful<br /><em>is in the air.</em></h2>
        <p>Be among the first to hear about new arrivals, fragrance stories and Somara updates.</p>
        <form onSubmit={submitNewsletter}>
          <input type="email" required maxLength={255} autoComplete="email" placeholder="Your email address" value={newsletterEmail} onChange={event => setNewsletterEmail(event.target.value)} />
          <input type="hidden" name="website" value="" />
          <button type="submit" aria-label={newsletterUnsubscribeMode ? "Unsubscribe from newsletter" : "Subscribe to newsletter"}><ArrowRight /></button>
        </form>
        {!newsletterUnsubscribeMode && <label className="newsletter-consent"><input type="checkbox" required checked={newsletterConsent} onChange={event => setNewsletterConsent(event.target.checked)} />I agree to receive Somara Fragrances news and updates by email.</label>}
        <button className="newsletter-mode-toggle" type="button" onClick={() => {
          setNewsletterUnsubscribeMode(mode => !mode);
          setNewsletterNotice("");
          setNewsletterNoticeError(false);
        }}>{newsletterUnsubscribeMode ? "Back to subscribe" : "Already subscribed? Unsubscribe"}</button>
        {newsletterNotice && <p className={`notice${newsletterNoticeError ? " notice-error" : ""}`} role={newsletterNoticeError ? "alert" : "status"}>{newsletterNotice}</p>}
      </section>
    </main>

    <footer className="footer">
      <div className="footer-main">
        <div className="footer-brand"><a className="footer-wordmark" href="#top">SOMARA</a><p>FRAGRANCES</p><span>Scents that Speak.</span></div>
        <div><p className="footer-label">EXPLORE</p><button onClick={() => goTo("collection")}>The collection</button><button onClick={() => goTo("story")}>Our world</button><button onClick={() => goTo("discover")}>Find your scent</button></div>
        <div><p className="footer-label">FOLLOW SOMARA</p><nav className="social-links" aria-label="Somara social media">
          <a href="https://www.instagram.com/somarafragrances/" target="_blank" rel="noopener noreferrer" aria-label="Instagram (opens in a new tab)" title="Instagram"><Instagram size={18} aria-hidden="true" /></a>
          <a href="https://www.snapchat.com/add/somarafragrance" target="_blank" rel="noopener noreferrer" aria-label="Snapchat (opens in a new tab)" title="Snapchat"><Ghost size={18} aria-hidden="true" /></a>
          <a href="https://www.tiktok.com/@somarafragrances" target="_blank" rel="noopener noreferrer" aria-label="TikTok (opens in a new tab)" title="TikTok"><Music2 size={18} aria-hidden="true" /></a>
        </nav></div>
        <div><p className="footer-label">CUSTOMER CARE</p><span>Nationwide delivery</span><span>Nigeria · NGN</span><button onClick={() => setPanel("track")}>Track an order</button><button onClick={() => setPanel("admin")}>Admin portal</button></div>
      </div>
      <div className="footer-bottom"><span>© {new Date().getFullYear()} SOMARA FRAGRANCES</span><span>MADE FOR THE ART OF BEING YOU</span><a href="#top">BACK TO TOP ↑</a></div>
    </footer>

    {selected && <div className="modal-backdrop" onClick={() => setSelected(null)}><div className="product-modal" onClick={e => e.stopPropagation()}>
      <button className="modal-close" onClick={() => setSelected(null)} aria-label="Close"><X /></button>
      <div className="modal-photo"><img src={productImage(selected)} alt={selected.name} /></div>
      <div className="modal-info"><p className="eyebrow">SOMARA FRAGRANCES</p><h2>{selected.name}</h2><p className="modal-mood">{productMood(selected)}</p>
        <p>{selected.description || "Discover this expression from The Presence Collection."}</p>
        <h4>FRAGRANCE NOTES</h4>
        <div className="note-list">
          {selected.top_notes && <span>Opening: {selected.top_notes}</span>}
          {selected.heart_notes && <span>Heart: {selected.heart_notes}</span>}
          {selected.base_notes && <span>Base: {selected.base_notes}</span>}
          {!selected.top_notes && !selected.heart_notes && !selected.base_notes && !noteArtwork[String(selected.name || "").toUpperCase()] && <span>Fragrance notes will be updated shortly.</span>}
        </div>
        {noteArtwork[String(selected.name || "").toUpperCase()] && <div className="modal-note-art">
          <img src={`${I}${noteArtwork[String(selected.name || "").toUpperCase()]}`} alt={`${selected.name} fragrance notes artwork`} />
        </div>}
        <div className="size-options" role="group" aria-label="Choose fragrance size">
          {sizeOptions(selected).map(option => <button
            type="button"
            key={option.size_ml}
            className={selectedSize === option.size_ml ? "size-option selected-size" : "size-option"}
            onClick={() => setSelectedSize(option.size_ml)}
          >
            <span>{option.size_ml} ml</span><strong>{money(option.price_ngn)}</strong>
          </button>)}
        </div>
        {(() => {
          const option = sizeOption(selected, selectedSize);
          return <>
            <p className="product-price modal-price">{money(option.price_ngn)} · {option.size_ml} ML</p>
            <p className="stock-label">{option.available_quantity > 0 ? `${option.available_quantity} AVAILABLE` : "CURRENTLY UNAVAILABLE"}</p>
            <button className="button button-dark add-cart-button" disabled={option.available_quantity < 1} onClick={() => addToCart(selected, option.size_ml)}>ADD TO BAG <ShoppingBag size={15} /></button>
          </>;
        })()}
      </div>
    </div></div>}

    {panel && <div className="modal-backdrop panel-backdrop" onClick={() => { if (!busy) setPanel(""); }}>
      <div className={`side-panel ${panel === "admin" ? "admin-panel" : ""}`} onClick={e => e.stopPropagation()}>
        <div className="panel-heading"><div><p className="eyebrow">SOMARA FRAGRANCES</p><h2>{panel === "cart" ? "Your bag" : panel === "checkout" ? "Checkout" : panel === "order-success" ? "Order received" : panel === "track" ? "Track your order" : "Admin portal"}</h2></div><button className="modal-close" onClick={() => setPanel("")}><X /></button></div>

        {panel === "cart" && <div className="panel-content">
          {!cart.length ? <div className="empty-state"><ShoppingBag size={28} /><p>Your bag is currently empty.</p><button className="button button-dark" onClick={() => { setPanel(""); goTo("collection"); }}>EXPLORE THE COLLECTION</button></div> :
            <>
              <div className="cart-lines">{cart.map(item => <div className="cart-line" key={`${item.id}-${item.selected_size_ml}`}>
                <img src={productImage(item)} alt={item.name || "Fragrance"} /><div className="cart-line-info"><h3>{item.name || "Loading fragrance…"}</h3><p>{money(item.selected_price_ngn)} · {item.selected_size_ml} ML</p>
                  {productsLoading ? <p>Checking current availability…</p> : (() => {
                    const latest = products.find(product => product.id === item.id && product.is_active);
                    const option = latest && sizeOption(latest, item.selected_size_ml);
                    return !option || option.available_quantity < 1
                      ? <p className="cart-unavailable">Currently unavailable</p>
                      : <div className="quantity-control"><button onClick={() => changeQuantity(item.id, item.selected_size_ml, -1)}><Minus size={13} /></button><span>{item.quantity}</span><button onClick={() => changeQuantity(item.id, item.selected_size_ml, 1)} disabled={item.quantity >= option.available_quantity}><Plus size={13} /></button></div>;
                  })()}
                </div><strong>{money(Number(item.selected_price_ngn) * item.quantity)}</strong><button className="remove-item" onClick={() => setCart(c => c.filter(x => x.id !== item.id || x.selected_size_ml !== item.selected_size_ml))} aria-label={`Remove ${item.name} ${item.selected_size_ml} ml`}><Trash2 size={15} /></button>
              </div>)}</div>
              <div className="cart-total"><span>Subtotal</span><strong>{money(cartTotal)}</strong></div>
              <p className="checkout-note">Delivery charges are calculated from the delivery location during checkout.</p>
              {productsError && <p className="checkout-note api-error" role="alert">Current stock could not be checked. Please try again before checkout.</p>}
              <button className="button button-dark panel-action" disabled={productsLoading || !cartHydrated || Boolean(productsError) || cartHasUnavailableItems} onClick={() => setPanel("checkout")}>CONTINUE TO CHECKOUT <ArrowRight size={15} /></button>
            </>}
        </div>}

        {panel === "checkout" && <form className="panel-content checkout-form" onSubmit={submitOrder}>
          <p className="checkout-note">Enter your delivery details. This creates an order in the Somara system.</p>
          {[
            ["customer_name", "Full name", "text"], ["customer_email", "Email address", "email"], ["customer_phone", "Phone number", "tel"]
          ].map(([key, label, type]) => <label key={key}>{label}<input required type={type} value={checkout[key]} onChange={e => setCheckout(v => ({ ...v, [key]: e.target.value }))} /></label>)}
          <label>State
            <select required value={checkout.delivery_state} onChange={event => setCheckout(value => ({ ...value, delivery_state: event.target.value, delivery_city: "" }))}>
              <option value="">Select a configured state</option>
              {[...new Set(activeDeliveryZones.map(zone => zone.state))].sort().map(state => <option key={state}>{state}</option>)}
            </select>
          </label>
          {activeDeliveryZones.some(zone => zone.state === checkout.delivery_state && zone.city) && <label>City
            <select
              required={!activeDeliveryZones.some(zone => zone.state === checkout.delivery_state && !zone.city)}
              value={checkout.delivery_city}
              onChange={event => setCheckout(value => ({ ...value, delivery_city: event.target.value }))}
            >
              {activeDeliveryZones.some(zone => zone.state === checkout.delivery_state && !zone.city)
                ? <option value="">General state delivery</option>
                : <option value="" disabled>Select a city</option>}
              {[...new Set(activeDeliveryZones.filter(zone => zone.state === checkout.delivery_state && zone.city).map(zone => zone.city))].sort().map(city => <option key={city}>{city}</option>)}
            </select>
          </label>}
          <label>Delivery address<textarea required rows="3" value={checkout.delivery_address} onChange={e => setCheckout(v => ({ ...v, delivery_address: e.target.value }))} /></label>
          <div className="cart-total"><span>Order subtotal</span><strong>{checkoutQuote ? money(checkoutQuote.subtotal_ngn) : "—"}</strong></div>
          <div className="cart-total"><span><Truck size={15} /> Delivery</span><strong>{checkoutQuote ? money(checkoutQuote.delivery_fee_ngn) : "—"}</strong></div>
          <div className="cart-total"><span>Total</span><strong>{checkoutQuote ? money(checkoutTotal) : "Calculating…"}</strong></div>
          {quoteError && <p className="checkout-note api-error" role="alert">{quoteError}</p>}
          {!deliveryZones.length && <div className="important-note"><strong>Delivery is not configured.</strong> An administrator must add delivery zones and fees before checkout can continue.</div>}
          <div className="important-note"><strong>Secure payment</strong> Payment is initiated by the backend and confirmed with Paystack. Your order is not marked paid based on a browser response.</div>
          {cartHasUnavailableItems && <p className="checkout-note api-error" role="alert">A bag item is no longer available. Return to your bag to update it.</p>}
          <button className="button button-dark panel-action" disabled={busy || productsLoading || Boolean(productsError) || cartHasUnavailableItems || !cart.length || !checkoutZone || !checkoutQuote}>{busy ? "PLACING ORDER…" : "CONTINUE TO PAYMENT"} <ArrowRight size={15} /></button>
          <button type="button" className="text-link" onClick={() => setPanel("cart")}>BACK TO BAG</button>
        </form>}

        {panel === "order-success" && <div className="panel-content empty-state">
          <Package size={35} /><p>{paymentStatus === "paid"
            ? "Your payment is confirmed."
            : paymentStatus === "paid_review"
              ? "Your payment is verified and being reviewed."
              : paymentStatus === "verification_error"
                ? "Your payment is not confirmed yet."
                : "Your order has been recorded."}</p><span className="reference-label">ORDER REFERENCE</span><strong className="order-reference">{orderReference || "Retrieving…"}</strong>
          <p className="checkout-note">
            Payment status: <strong>{paymentStatus || "unpaid"}</strong>.{" "}
            {paymentStatus === "verifying"
              ? "We’re checking the transaction securely with Paystack."
              : paymentStatus === "unpaid"
                ? "Stock is reserved for a limited time while payment is completed."
                : paymentStatus === "failed"
                  ? "The reservation has been released. Place a new order to try again."
                  : paymentStatus === "expired"
                    ? "The reservation expired. Place a new order to try again."
                    : paymentStatus === "paid_review"
                      ? "The payment is verified and awaiting review before fulfillment."
                      : "Your payment and order status are available through order tracking."}
          </p>
          {confirmationOrder && <div className="confirmation-summary">
            <p className="confirmation-date">Placed {confirmationOrder.created_at ? new Date(confirmationOrder.created_at).toLocaleString() : ""}</p>
            <div className="confirmation-items">{(confirmationOrder.items || []).map((item, index) => <p key={`${item.product_id || item.product_name}-${item.size_ml}-${index}`}>
              <span>{item.product_name} · {item.size_ml || "—"} ml × {item.quantity}</span>
              <strong>{money(item.line_total_ngn)}</strong>
            </p>)}</div>
            <p><span>Subtotal</span><strong>{money(confirmationOrder.subtotal_ngn)}</strong></p>
            <p><span>Delivery</span><strong>{money(confirmationOrder.delivery_fee_ngn)}</strong></p>
            <p className="confirmation-total"><span>Total</span><strong>{money(confirmationOrder.total_ngn)}</strong></p>
            <p><span>Fulfilment</span><strong>{customerOrderStatus(confirmationOrder.order_status)}</strong></p>
          </div>}
          {paymentStatus === "unpaid" && <button className="button button-dark" disabled={busy} onClick={startPayment}>{busy ? "STARTING PAYMENT…" : "PAY SECURELY"} <ArrowRight size={15} /></button>}
          {paymentStatus === "verification_error" && paymentReference && <button className="button button-dark" disabled={busy} onClick={() => verifyPayment(paymentReference)}>{busy ? "VERIFYING…" : "VERIFY PAYMENT STATUS"} <RefreshCw size={15} /></button>}
          <button className="button button-dark" onClick={() => { setPanel("track"); setTrackingReference(orderReference); }}>TRACK THIS ORDER</button>
        </div>}

        {panel === "track" && <form className="panel-content checkout-form" onSubmit={trackOrder}>
          <p className="checkout-note">Enter the order reference and checkout email. These details are matched privately before order information is shown.</p>
          <label>Order reference<input required autoComplete="off" maxLength={28} placeholder="e.g. SOM-…" value={trackingReference} onChange={e => setTrackingReference(e.target.value)} /></label>
          <label>Checkout email<input required type="email" autoComplete="email" value={trackingEmail} onChange={e => setTrackingEmail(e.target.value)} /></label>
          <button className="button button-dark panel-action" disabled={busy}>{busy ? "CHECKING…" : "TRACK ORDER"} <ArrowRight size={15} /></button>
          {trackingError && <p className="checkout-note api-error" role="alert">{trackingError}</p>}
          {trackingResult && <div className="tracking-result">
            <p className="tracking-reference"><strong>{trackingResult.reference}</strong><span>Placed {new Date(trackingResult.created_at).toLocaleString()}</span></p>
            {trackingResult.exception_status && <p className="tracking-exception" role="status">Order update: {customerOrderStatus(trackingResult.exception_status)}</p>}
            <div className="tracking-status-grid"><p>Payment status<strong>{trackingResult.payment_status.replaceAll("_", " ")}</strong></p><p>Fulfilment status<strong>{customerOrderStatus(trackingResult.order_status)}</strong></p></div>
            <h3>Order progress</h3>
            <ol className="tracking-timeline">{trackingResult.timeline.map(step => <li className={step.completed ? "timeline-complete" : ""} key={step.key}>
              <span className="timeline-marker" aria-hidden="true" />
              <div><strong>{step.label}</strong>{step.occurred_at && <time>{new Date(step.occurred_at).toLocaleString()}</time>}</div>
            </li>)}</ol>
            <h3>Fragrances</h3>
            <div className="tracking-items">{trackingResult.items.map((item, index) => <p key={`${item.product_name}-${item.size_ml}-${index}`}>
              <span>{item.product_name} · {item.size_ml || "—"} ml × {item.quantity}</span><strong>{money(item.line_total_ngn)}</strong>
            </p>)}</div>
            <div className="tracking-totals"><p><span>Subtotal</span><strong>{money(trackingResult.subtotal_ngn)}</strong></p><p><span>Delivery</span><strong>{money(trackingResult.delivery_fee_ngn)}</strong></p><p><span>Total</span><strong>{money(trackingResult.total_ngn)}</strong></p></div>
            <h3>Delivery</h3>
            <p>{[trackingResult.delivery_city, trackingResult.delivery_state].filter(Boolean).join(", ")}</p>
            <p>{trackingResult.delivery_address}</p>
          </div>}
        </form>}

        {panel === "admin" && <div className="panel-content admin-content">
          {!token ? <form className="checkout-form" onSubmit={adminLogin}>
            <p className="checkout-note">Sign in with the admin email and password configured for the Somara backend.</p>
            <label>Admin email<input type="email" required value={adminEmail} onChange={e => setAdminEmail(e.target.value)} /></label>
            <label>Password<input type="password" required value={adminPassword} onChange={e => setAdminPassword(e.target.value)} /></label>
            <button className="button button-dark panel-action" disabled={busy}>{busy ? "SIGNING IN…" : "SIGN IN"} <ShieldCheck size={15} /></button>
          </form> :
            <>
              <div className="admin-toolbar"><div className="admin-tabs">
                {["dashboard", "products", "inventory", "orders", "reports", "delivery", "newsletter"].map(tab => <button key={tab} className={adminTab === tab ? "active" : ""} onClick={() => setAdminTab(tab)}>{tab === "dashboard" ? "Overview" : tab === "newsletter" ? "Newsletter" : tab[0].toUpperCase() + tab.slice(1)}</button>)}
              </div><div className="admin-tools"><button onClick={() => loadAdminData()}><RefreshCw size={14} /> Refresh</button><button onClick={logoutAdmin}><LogOut size={14} /> Log out</button></div></div>
              {adminTab === "dashboard" && dashboard && <div className="dashboard-grid">
                {[
                  ["Orders", dashboard.total_orders], ["Paid revenue", money(dashboard.total_revenue_ngn)],
                  ["Paid orders", dashboard.paid_orders], ["Pending orders", dashboard.pending_orders],
                  ["Delivered", dashboard.delivered_orders], ["Cancelled", dashboard.cancelled_orders],
                  ["Active products", dashboard.active_products], ["Out-of-stock variants", dashboard.out_of_stock_variants],
                  ["Low-stock variants", dashboard.low_stock_variants], ["Newsletter subscribers", dashboard.newsletter_subscribers],
                ].map(([label, value]) => <div className="dashboard-card" key={label}><small>{label}</small><strong>{value}</strong></div>)}
                <div className="admin-list dashboard-recent"><h3>Recent orders</h3>
                  {dashboard.recent_orders.map(order => <p key={order.id}><strong>{order.reference}</strong><span>{order.order_status} · {money(order.total_ngn)}</span></p>)}
                </div>
              </div>}
              {adminTab === "products" && <>
                <form className="admin-product-form" onSubmit={saveAdminProduct}>
                  <h3>{editingId ? "Edit product" : "Add a product"}</h3>
                  <div className="admin-form-grid">
                    <label>Name<input required value={productForm.name} onChange={e => setProductForm(v => ({ ...v, name: e.target.value }))} /></label>
                    <label>Slug<input required value={productForm.slug} onChange={e => setProductForm(v => ({ ...v, slug: e.target.value }))} /></label>
                    <label>Category<input value={productForm.category} onChange={e => setProductForm(v => ({ ...v, category: e.target.value }))} /></label>
                    <label>Fragrance family<input value={productForm.fragrance_family} onChange={e => setProductForm(v => ({ ...v, fragrance_family: e.target.value }))} /></label>
                    <label>Intensity<input value={productForm.intensity} onChange={e => setProductForm(v => ({ ...v, intensity: e.target.value }))} /></label>
                    <label>Occasions<input value={productForm.occasions} onChange={e => setProductForm(v => ({ ...v, occasions: e.target.value }))} placeholder="Comma-separated, based on approved product details" /></label>
                    <label>10 ml price (₦)<input type="number" min="1" value={productForm.price_10ml_ngn} onChange={e => setProductForm(v => ({ ...v, price_10ml_ngn: e.target.value }))} /></label>
                    <label>10 ml stock<input type="number" min="0" required value={productForm.stock_10ml_quantity} onChange={e => setProductForm(v => ({ ...v, stock_10ml_quantity: e.target.value }))} /></label>
                    <label>Primary size (ml)<input type="number" min="1" required value={productForm.size_ml} onChange={e => setProductForm(v => ({ ...v, size_ml: e.target.value }))} /></label>
                    <label>Price (₦) · {productForm.size_ml} ml<input type="number" min="1" required value={productForm.price_ngn} onChange={e => setProductForm(v => ({ ...v, price_ngn: e.target.value }))} /></label>
                    <label>Stock · {productForm.size_ml} ml<input type="number" min="0" required value={productForm.stock_quantity} onChange={e => setProductForm(v => ({ ...v, stock_quantity: e.target.value }))} /></label>
                    <label>Stock change reason<input maxLength={255} required={Boolean(editingId)} value={productForm.stock_change_reason || ""} onChange={e => setProductForm(v => ({ ...v, stock_change_reason: e.target.value }))} placeholder="Reason for stock adjustment" /></label>
                    <label>Image URL<input value={productForm.image_url} onChange={e => setProductForm(v => ({ ...v, image_url: e.target.value }))} placeholder="/images/ase-product.jpeg or https://…" /></label>
                    <label>Upload image<input type="file" accept="image/jpeg,image/png,image/webp" onChange={uploadProductImage} /></label>
                  </div>
                  <label>Description<textarea rows="2" value={productForm.description} onChange={e => setProductForm(v => ({ ...v, description: e.target.value }))} /></label>
                  <div className="admin-form-grid notes-grid">
                    <label>Opening notes<input value={productForm.top_notes} onChange={e => setProductForm(v => ({ ...v, top_notes: e.target.value }))} /></label>
                    <label>Heart notes<input value={productForm.heart_notes} onChange={e => setProductForm(v => ({ ...v, heart_notes: e.target.value }))} /></label>
                    <label>Base notes<input value={productForm.base_notes} onChange={e => setProductForm(v => ({ ...v, base_notes: e.target.value }))} /></label>
                  </div>
                  <label className="active-check"><input type="checkbox" checked={productForm.is_active} onChange={e => setProductForm(v => ({ ...v, is_active: e.target.checked }))} /> Active on website</label>
                  <div className="admin-form-actions"><button className="button button-dark" disabled={busy}>{editingId ? "SAVE CHANGES" : "CREATE PRODUCT"}</button>{editingId && <button type="button" className="text-link" onClick={() => { setEditingId(null); setProductForm(emptyProduct); }}>CANCEL EDIT</button>}</div>
                </form>
                <div className="admin-list"><h3>Products ({adminProducts.length})</h3>{adminProducts.map(p => <div className="admin-list-row" key={p.id}>
                  <img src={productImage(p)} alt="" /><div><strong>{p.name}</strong><small>{p.price_10ml_ngn ? `10ml ${money(p.price_10ml_ngn)} · Stock: ${p.stock_10ml_quantity} | ` : ""}{p.size_ml}ml {money(p.price_ngn)} · Stock: {p.stock_quantity} · {p.is_active ? "Active" : "Inactive"}</small></div>
                  <button onClick={() => startEdit(p)}>Edit</button>{p.is_active && <button className="danger-action" onClick={() => deactivateProduct(p)}>Deactivate</button>}
                </div>)}</div>
              </>}
              {adminTab === "inventory" && <div className="admin-list"><h3>Stock by fragrance and size</h3>
                <p className="checkout-note">Available quantity equals stock minus active reservations. Variant quantities remain independent. Adjustments can be made from Edit Product and are recorded in stock history.</p>
                {inventory.map(product => <section className="inventory-product" key={product.product_id}>
                  <div className="inventory-product-heading"><strong>{product.product_name}</strong><span>{product.is_active ? "Active" : "Inactive"}</span><button type="button" onClick={() => { const found = adminProducts.find(item => item.id === product.product_id); if (found) { startEdit(found); setAdminTab("products"); } }}>EDIT PRODUCT</button></div>
                  <div className="inventory-variants">{product.variants.map(variant => <div className="inventory-variant" key={variant.size_ml}>
                    <strong>{variant.size_ml} ml</strong><span>Stock {variant.stock_quantity}</span><span>Reserved {variant.reserved_quantity}</span><span>Available {variant.available_quantity}</span><span className={`stock-state ${variant.stock_status}`}>{variant.stock_status.replaceAll("_", " ")}</span><small>Alert threshold: {variant.low_stock_threshold}</small>
                  </div>)}</div>
                </section>)}
                <details className="order-history inventory-history"><summary>Recent stock movements ({stockMovements.length})</summary>
                  {stockMovements.length ? stockMovements.map(movement => <p key={movement.id}>{new Date(movement.created_at).toLocaleString()} · {movement.product_name} {movement.size_ml} ml · {movement.previous_quantity} → {movement.new_quantity} ({movement.change_quantity > 0 ? "+" : ""}{movement.change_quantity}) · {movement.reason} · Admin ID {movement.changed_by_user_id ?? "system"}</p>) : <p>No stock movement records yet. Historical changes before this feature are not reconstructed.</p>}
                </details>
              </div>}
              {adminTab === "orders" && <div className="admin-list"><h3>Customer orders</h3>
                <form className="admin-filter-row" onSubmit={event => { event.preventDefault(); loadAdminOrders(0); }}>
                  <input placeholder="Search order reference" aria-label="Search order reference" value={adminSearch} onChange={event => setAdminSearch(event.target.value)} />
                  <select value={orderStatusFilter} onChange={event => { const value = event.target.value; setOrderStatusFilter(value); loadAdminOrders(0, adminSearch, value, paymentStatusFilter); }}><option value="">All order statuses</option>{["pending", "confirmed", "processing", "dispatched", "delivered", "cancelled"].map(status => <option key={status}>{status}</option>)}</select>
                  <select aria-label="Filter by payment status" value={paymentStatusFilter} onChange={event => { const value = event.target.value; setPaymentStatusFilter(value); loadAdminOrders(0, adminSearch, orderStatusFilter, value); }}><option value="">All payment statuses</option>{["unpaid", "paid", "paid_review", "failed", "expired", "cancelled"].map(status => <option key={status}>{status}</option>)}</select>
                  <button type="submit" className="button button-dark" disabled={busy}>SEARCH</button>
                </form>
                {adminOrders.filter(order => (!orderStatusFilter || order.order_status === orderStatusFilter) && (!paymentStatusFilter || order.payment_status === paymentStatusFilter) && (!adminSearch || `${order.reference} ${order.customer_name} ${order.customer_email}`.toLowerCase().includes(adminSearch.toLowerCase()))).length === 0 ? <p className="checkout-note">No orders match this filter.</p> : adminOrders.filter(order => (!orderStatusFilter || order.order_status === orderStatusFilter) && (!paymentStatusFilter || order.payment_status === paymentStatusFilter) && (!adminSearch || `${order.reference} ${order.customer_name} ${order.customer_email}`.toLowerCase().includes(adminSearch.toLowerCase()))).map(o => <div className="admin-order" key={o.id}>
                  <div className="admin-order-head"><strong>{o.reference}</strong><span>{money(o.total_ngn)}</span></div>
                  <p>{o.customer_name} · {o.customer_email} · {o.customer_phone}</p>
                  <p>{o.delivery_city ? `${o.delivery_city}, ` : ""}{o.delivery_state} · {o.delivery_address}</p>
                  <p>Subtotal {money(o.subtotal_ngn)} · Delivery {money(o.delivery_fee_ngn)} · Payment: {o.payment_status} · Amount: {money(o.total_ngn)}</p>
                  <p>Payment method: {o.payment_method || "—"} · Transaction reference: {o.payment_reference || "—"} · Transaction ID: {o.payment_transaction_id || "—"} · Paid: {o.paid_at ? new Date(o.paid_at).toLocaleString() : "—"}</p>
                  <div className="admin-order-items">{o.items.map((item, index) => <span key={`${item.product_id}-${item.size_ml}-${index}`}>{item.product_name}{item.size_ml ? ` (${item.size_ml} ml)` : ""} × {item.quantity} · {money(item.line_total_ngn)}</span>)}</div>
                  <label>Internal note<input placeholder="Add a note to the order history" onKeyDown={event => { if (event.key === "Enter") { event.preventDefault(); updateOrderStatus(o.id, o.order_status, event.currentTarget.value); event.currentTarget.value = ""; } }} /></label>
                  <details className="order-history"><summary>Order history</summary>{o.history.map((entry, index) => <p key={`${entry.created_at}-${index}`}>{new Date(entry.created_at).toLocaleString()} · {entry.from_status || "created"} → {entry.to_status}{entry.note ? ` · ${entry.note}` : ""}</p>)}</details>
                  <label>Order status<select value={o.order_status} onChange={e => updateOrderStatus(o.id, e.target.value)}>{["pending", "confirmed", "processing", "dispatched", "delivered", "cancelled"].map(s => <option key={s} value={s}>{s}</option>)}</select></label>
                </div>)}
                <div className="admin-pagination"><span>{orderCount ? `Showing ${orderPage * 100 + 1}–${Math.min((orderPage + 1) * 100, orderCount)} of ${orderCount}` : "No matching orders"}</span><button type="button" disabled={busy || orderPage === 0} onClick={() => loadAdminOrders(orderPage - 1)}>PREVIOUS</button><button type="button" disabled={busy || (orderPage + 1) * 100 >= orderCount} onClick={() => loadAdminOrders(orderPage + 1)}>NEXT</button></div>
              </div>}
              {adminTab === "reports" && adminReports && <div className="admin-list">
                <h3>Commerce reports</h3>
                <p className="checkout-note">Paid revenue and fragrance sales include successfully paid orders only. Pending, failed, expired, cancelled, and review payments are excluded.</p>
                <div className="dashboard-grid report-summary">
                  <div className="dashboard-card"><small>Paid orders</small><strong>{adminReports.paid_orders}</strong></div>
                  <div className="dashboard-card"><small>Paid revenue</small><strong>{money(adminReports.paid_revenue_ngn)}</strong></div>
                  <div className="dashboard-card"><small>Pending payments</small><strong>{adminReports.pending_payments}</strong></div>
                  <div className="dashboard-card"><small>Cancelled orders</small><strong>{adminReports.cancelled_orders}</strong></div>
                </div>
                <h3>Orders by date</h3>
                {adminReports.orders_by_date.map(day => <div className="report-row" key={day.date}><strong>{day.date}</strong><span>{day.orders} orders · {day.paid_orders} paid · {money(day.paid_revenue_ngn)}</span></div>)}
                <h3>Orders by status</h3>
                {adminReports.orders_by_status.map(status => <div className="report-row" key={status.status}><strong>{status.status}</strong><span>{status.orders} orders</span></div>)}
                <h3>Best-selling fragrances · paid orders</h3>
                {adminReports.best_selling_fragrances.map(item => <div className="report-row" key={item.product_id}><strong>{item.product_name}</strong><span>{item.quantity_sold} sold · {money(item.sales_ngn)}</span></div>)}
                <h3>Sales by fragrance size · paid orders</h3>
                {adminReports.sales_by_size.map(item => <div className="report-row" key={item.size_ml}><strong>{item.size_ml || "Unspecified"} ml</strong><span>{item.quantity_sold} sold · {money(item.sales_ngn)}</span></div>)}
                <h3>Current available stock</h3>
                {adminReports.current_stock.map(item => <div className="report-row" key={`${item.product_id}-${item.size_ml}`}><strong>{item.product_name} · {item.size_ml} ml</strong><span>{item.available_quantity} available · {item.stock_status.replaceAll("_", " ")}</span></div>)}
              </div>}
              {adminTab === "delivery" && <div className="admin-list">
                <h3>Delivery zones and fees</h3>
                <form className="admin-product-form zone-form" onSubmit={createDeliveryZone}>
                  <div className="admin-form-grid">
                    <label>State<input required value={zoneForm.state} onChange={event => setZoneForm(value => ({ ...value, state: event.target.value }))} /></label>
                    <label>City (optional)<input value={zoneForm.city} onChange={event => setZoneForm(value => ({ ...value, city: event.target.value }))} /></label>
                    <label>Delivery fee (₦)<input type="number" min="0" step="0.01" required value={zoneForm.fee_ngn} onChange={event => setZoneForm(value => ({ ...value, fee_ngn: event.target.value }))} /></label>
                  </div>
                  <button className="button button-dark" disabled={busy}>{editingZoneId ? "SAVE DELIVERY ZONE" : "ADD DELIVERY ZONE"}</button>
                  {editingZoneId && <button type="button" className="text-link" onClick={() => { setEditingZoneId(null); setZoneForm({ state: "", city: "", fee_ngn: "", is_active: true }); }}>CANCEL EDIT</button>}
                </form>
                {deliveryZones.map(zone => <div className="admin-list-row zone-row" key={zone.id}><div><strong>{zone.city ? `${zone.city}, ` : ""}{zone.state}</strong><small>{money(zone.fee_ngn)} · {zone.is_active ? "Active" : "Inactive"}</small></div><div className="zone-actions"><button onClick={() => editDeliveryZone(zone)}>Edit</button><button onClick={() => toggleDeliveryZone(zone)}>{zone.is_active ? "Deactivate" : "Activate"}</button></div></div>)}
              </div>}
              {adminTab === "newsletter" && <div className="admin-list"><div className="admin-list-heading"><h3>Newsletter subscribers ({newsletterSubscribers.length})</h3><button type="button" onClick={exportNewsletterSubscribers}>EXPORT CSV</button></div>
                {newsletterSubscribers.map(subscriber => <div className="admin-list-row subscriber-row" key={subscriber.id}><div><strong>{subscriber.email}</strong><small>{subscriber.is_active ? "Subscribed" : "Unsubscribed"} · {new Date(subscriber.subscribed_at).toLocaleDateString()}</small></div><button onClick={() => toggleNewsletterSubscriber(subscriber)}>{subscriber.is_active ? "Unsubscribe" : "Resubscribe"}</button></div>)}
              </div>}
            </>}
        </div>}
      </div>
    </div>}

    {notice && <div className="toast" role="status"><span>{notice}</span><button onClick={() => setNotice("")}><X size={16} /></button></div>}
  </div>;
}

export default App;
