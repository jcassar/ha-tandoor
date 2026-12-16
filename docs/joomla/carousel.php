<?php

/**
 * Category view, "carousel" layout: one slide per article of the category, with its intro picture, its title and
 * the start of its text, each linking to the article. Made for the Recipes menu of ha-tandoor's Joomla guide. The
 * slides turn every 10 seconds (the menu item's "Seconds per slide") until the visitor clicks previous, next, a dot
 * or a recipe: then they stay where the visitor puts them.
 * Goes in templates/<your template>/html/com_content/category/, with carousel.xml.
 *
 * Copyright (c) 2026 Cassar & Son Industries L.L.C.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

defined('_JEXEC') or die;

use Joomla\CMS\HTML\HTMLHelper;
use Joomla\CMS\Language\Text;
use Joomla\CMS\Router\Route;
use Joomla\Component\Content\Site\Helper\RouteHelper;

$items    = $this->items ?? [];
$carousel = 'category-carousel-' . (int) $this->category->id;
$interval = max(2, (int) $this->params->get('carousel_interval', 10)) * 1000;

// ride: Joomla's helper sets false by default, over the data-bs-ride attribute: the slides would never turn.
HTMLHelper::_('bootstrap.carousel', '#' . $carousel, ['interval' => $interval, 'pause' => 'hover', 'ride' => 'carousel']);
$this->document->getWebAssetManager()->addInlineStyle(
    '.category-carousel .carousel-item img{width:100%;height:28rem;object-fit:cover;border-radius:.5rem}'
    . '.category-carousel .carousel-item .no-picture{height:28rem;border-radius:.5rem;background:#5a6a7a}'
    . '.category-carousel .carousel-caption{left:8%;right:8%;bottom:2.5rem;padding:.75rem 1.25rem;'
    . 'border-radius:.5rem;background:rgba(0,0,0,.55);text-align:left}'
    . '.category-carousel .carousel-caption h2{font-size:1.5rem;margin:0 0 .25rem}'
    . '.category-carousel .carousel-caption a{color:#fff;text-decoration:none}'
    . '.category-carousel .carousel-caption p{margin:0;font-size:1rem}'
    . '.category-carousel .carousel-indicators{margin-bottom:.5rem}'
    . '@media (max-width:767px){.category-carousel .carousel-item img,.category-carousel .no-picture{height:16rem}'
    . '.category-carousel .carousel-caption p{display:none}}'
);
// The slides turn by themselves until the visitor takes over: a click on previous, next, a dot or a recipe, or an
// arrow key, stops them for the rest of the visit. (Bootstrap alone would start turning them again after a click.)
$this->document->getWebAssetManager()->addInlineScript(
    '(() => {'
    . 'const id = ' . json_encode($carousel) . ';'
    . 'let stopped = false;'
    . 'const stop = (el) => {'
    . 'if (stopped || !window.bootstrap) return;'
    . 'stopped = true;'
    . 'el.removeAttribute("data-bs-ride");'
    . 'el.setAttribute("data-bs-interval", "false");'
    . 'const old = bootstrap.Carousel.getInstance(el);'
    . 'if (old) { old.pause(); old.dispose(); }'
    . 'bootstrap.Carousel.getOrCreateInstance(el, {interval: false, ride: false, pause: false});'
    . '};'
    // On the document, in the capture phase: the script runs in the page's head, before the carousel is there, and
    // this comes before Bootstrap's own click handler, which then moves the new, still carousel.
    . 'document.addEventListener("click", (e) => {'
    . 'const el = e.target.closest && e.target.closest("#" + id);'
    . 'if (el && e.target.closest(".carousel-control-prev, .carousel-control-next, [data-bs-slide-to], .carousel-item a")) stop(el);'
    . '}, true);'
    . 'document.addEventListener("keydown", (e) => {'
    . 'const el = e.target.closest && e.target.closest("#" + id);'
    . 'if (el && (e.key === "ArrowLeft" || e.key === "ArrowRight")) stop(el);'
    . '}, true);'
    . '})();'
);
?>
<div class="com-content-category-carousel category-carousel">
    <?php if ($this->params->get('show_page_heading')) : ?>
        <div class="page-header">
            <h1><?php echo $this->escape($this->params->get('page_heading')); ?></h1>
        </div>
    <?php endif; ?>

    <?php if (!$items) : ?>
        <p><?php echo Text::_('COM_CONTENT_NO_ARTICLES'); ?></p>
    <?php else : ?>
        <div id="<?php echo $carousel; ?>" class="carousel slide" data-bs-ride="carousel" data-bs-interval="<?php echo $interval; ?>">
            <?php if (count($items) > 1) : ?>
                <div class="carousel-indicators">
                    <?php foreach ($items as $i => $item) : ?>
                        <button type="button" data-bs-target="#<?php echo $carousel; ?>" data-bs-slide-to="<?php echo $i; ?>"
                            <?php echo $i === 0 ? 'class="active" aria-current="true"' : ''; ?>
                            aria-label="<?php echo $this->escape($item->title); ?>"></button>
                    <?php endforeach; ?>
                </div>
            <?php endif; ?>

            <div class="carousel-inner">
                <?php foreach ($items as $i => $item) :
                    $images  = json_decode($item->images ?? '') ?: new \stdClass();
                    $picture = !empty($images->image_intro) ? HTMLHelper::_('cleanImageURL', $images->image_intro)->url : '';
                    $link    = Route::_(RouteHelper::getArticleRoute($item->slug, $item->catid, $item->language));
                    // The first paragraph with words in it (a recipe's description), else the start of the text.
                    $text = '';
                    preg_match_all('#<p[^>]*>(.*?)</p>#is', (string) $item->introtext, $paragraphs);
                    foreach ($paragraphs[1] as $paragraph) {
                        if ($text = trim(preg_replace('/\s+/', ' ', strip_tags($paragraph)))) {
                            break;
                        }
                    }
                    if ($text === '') {
                        $text = preg_replace('#<br\s*/?>|</(p|li|h\d)>#i', ' ', (string) $item->introtext);
                        $text = trim(preg_replace('/\s+/', ' ', strip_tags($text)));
                    }
                    $text = HTMLHelper::_('string.truncate', $text, 200, true, false);
                    ?>
                    <div class="carousel-item<?php echo $i === 0 ? ' active' : ''; ?>">
                        <a href="<?php echo $link; ?>" tabindex="-1">
                            <?php if ($picture) : ?>
                                <img src="<?php echo $this->escape($picture); ?>" class="d-block"
                                    alt="<?php echo $this->escape($images->image_intro_alt ?? $item->title); ?>">
                            <?php else : ?>
                                <div class="no-picture"></div>
                            <?php endif; ?>
                        </a>
                        <div class="carousel-caption">
                            <h2><a href="<?php echo $link; ?>"><?php echo $this->escape($item->title); ?></a></h2>
                            <?php if ($text) : ?>
                                <p><?php echo $this->escape($text); ?></p>
                            <?php endif; ?>
                        </div>
                    </div>
                <?php endforeach; ?>
            </div>

            <?php if (count($items) > 1) : ?>
                <button class="carousel-control-prev" type="button" data-bs-target="#<?php echo $carousel; ?>" data-bs-slide="prev">
                    <span class="carousel-control-prev-icon" aria-hidden="true"></span>
                    <span class="visually-hidden"><?php echo Text::_('JPREVIOUS'); ?></span>
                </button>
                <button class="carousel-control-next" type="button" data-bs-target="#<?php echo $carousel; ?>" data-bs-slide="next">
                    <span class="carousel-control-next-icon" aria-hidden="true"></span>
                    <span class="visually-hidden"><?php echo Text::_('JNEXT'); ?></span>
                </button>
            <?php endif; ?>
        </div>
    <?php endif; ?>
</div>
